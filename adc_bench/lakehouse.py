"""Service 2: Borderless Lakehouse (Apache Iceberg over local Parquet + SQLite catalog).

In production GCP, this maps to BigLake / Borderless Lakehouse for Apache Iceberg on GCS.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pyarrow as pa
from pyiceberg.catalog.sql import SqlCatalog

from adc_bench.config import BenchmarkConfig

ICEBERG_NAMESPACE = "lakehouse"


class BorderlessLakehouse:
    """Manages local Apache Iceberg tables that BigQuery (DuckDB) and AlloyDB query zero-copy."""

    def __init__(self, config: BenchmarkConfig) -> None:
        self.config = config
        self.config.state_dir.mkdir(parents=True, exist_ok=True)
        self.config.iceberg_warehouse.mkdir(parents=True, exist_ok=True)
        self.catalog = SqlCatalog(
            "borderless_lakehouse",
            **{
                "uri": f"sqlite:///{self.config.iceberg_catalog_db.resolve()}",
                "warehouse": f"file://{self.config.iceberg_warehouse.resolve()}",
            },
        )
        namespaces = {ns[0] for ns in self.catalog.list_namespaces()}
        if ICEBERG_NAMESPACE not in namespaces:
            self.catalog.create_namespace(ICEBERG_NAMESPACE)

    def reset(self) -> None:
        """Clear local Iceberg warehouse and catalog for a clean deterministic build."""
        if self.config.iceberg_warehouse.exists():
            shutil.rmtree(self.config.iceberg_warehouse)
        if self.config.iceberg_catalog_db.exists():
            self.config.iceberg_catalog_db.unlink()
        self.config.iceberg_warehouse.mkdir(parents=True, exist_ok=True)
        self.catalog = SqlCatalog(
            "borderless_lakehouse",
            **{
                "uri": f"sqlite:///{self.config.iceberg_catalog_db.resolve()}",
                "warehouse": f"file://{self.config.iceberg_warehouse.resolve()}",
            },
        )
        self.catalog.create_namespace(ICEBERG_NAMESPACE)

    def write_table(self, table_name: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
        """Write rows as an Apache Iceberg table and return snapshot metadata."""
        arrow_table = pa.Table.from_pylist(rows)
        ident = f"{ICEBERG_NAMESPACE}.{table_name}"
        if self.catalog.table_exists(ident):
            self.catalog.drop_table(ident)
        tbl = self.catalog.create_table(ident, schema=arrow_table.schema)
        tbl.append(arrow_table)
        snap = tbl.current_snapshot()
        return {
            "table": ident,
            "rows": len(rows),
            "snapshot_id": snap.snapshot_id if snap else None,
            "metadata_location": tbl.metadata_location,
        }

    def list_tables(self) -> list[str]:
        return [t[1] for t in self.catalog.list_tables(ICEBERG_NAMESPACE)]

    def get_parquet_files(self, table_name: str) -> list[str]:
        """Return local Parquet file paths from the current Iceberg snapshot for zero-copy reads."""
        tbl = self.catalog.load_table(f"{ICEBERG_NAMESPACE}.{table_name}")
        files: list[str] = []
        for task in tbl.scan().plan_files():
            path = task.file.file_path
            if path.startswith("file://"):
                path = path[len("file://") :]
            files.append(path)
        return files

    def describe_raw_schema(self, table_name: str) -> list[dict[str, str]]:
        tbl = self.catalog.load_table(f"{ICEBERG_NAMESPACE}.{table_name}")
        return [{"column": f.name, "type": str(f.field_type)} for f in tbl.schema().fields]
