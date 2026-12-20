"""Service 3: BigQuery analytical engine (local DuckDB querying Iceberg Parquet zero-copy).

Supports both raw-schema mode (no policy gate) and Knowledge Catalog governed mode.
"""

from __future__ import annotations

from typing import Any

import duckdb

from adc_bench.config import CallerRole
from adc_bench.knowledge_catalog import KnowledgeCatalog, PolicyViolationError
from adc_bench.lakehouse import BorderlessLakehouse


class BigQueryLocalStore:
    """Local DuckDB analytical engine mounted zero-copy over Borderless Lakehouse Iceberg files."""

    def __init__(self, lakehouse: BorderlessLakehouse) -> None:
        self.lakehouse = lakehouse
        self.conn = duckdb.connect(database=":memory:")
        self._register_iceberg_views()

    def _register_iceberg_views(self) -> None:
        for table_name in self.lakehouse.list_tables():
            files = self.lakehouse.get_parquet_files(table_name)
            if not files:
                continue
            escaped = ", ".join("'" + f.replace("'", "''") + "'" for f in files)
            self.conn.execute(
                f"CREATE OR REPLACE VIEW {table_name} AS SELECT * FROM read_parquet([{escaped}])"
            )

    def raw_schema_summary(self) -> dict[str, list[dict[str, str]]]:
        return {t: self.lakehouse.describe_raw_schema(t) for t in sorted(self.lakehouse.list_tables())}

    def query(
        self,
        sql: str,
        *,
        role: CallerRole = "ops_analyst",
        catalog: KnowledgeCatalog | None = None,
    ) -> dict[str, Any]:
        """Run a read-only SQL query against BigQuery/Iceberg views."""
        cleaned = sql.strip().rstrip(";")
        first_token = cleaned.split(None, 1)[0].upper() if cleaned else ""
        if first_token not in {"SELECT", "WITH"}:
            return {"error": "READ_ONLY_ERROR: Only SELECT/WITH queries are permitted."}

        if catalog is not None:
            try:
                catalog.enforce_sql_policy(store="bigquery", sql=cleaned, role=role)
            except PolicyViolationError as exc:
                return {
                    "error": "POLICY_DENIED",
                    "policy_tag": exc.policy_tag,
                    "blocked_columns": exc.blocked_columns,
                    "message": str(exc),
                }

        try:
            cur = self.conn.execute(cleaned)
            cols = [d[0] for d in cur.description] if cur.description else []
            rows = [dict(zip(cols, r)) for r in cur.fetchall()]
            return {"columns": cols, "rows": rows, "row_count": len(rows)}
        except Exception as exc:
            return {"error": f"SQL_ERROR: {exc}"}
