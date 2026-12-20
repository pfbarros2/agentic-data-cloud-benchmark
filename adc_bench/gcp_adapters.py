"""Production GCP client adapters for BigQuery, Spanner, AlloyDB, and Dataplex Knowledge Catalog.

These adapters are NOT executed in local ($0) benchmark mode; they provide the production interface
mapping directly to the Terraform resources in infra/terraform/.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from adc_bench.config import BenchmarkConfig, CallerRole


@dataclass
class GCPAdapterStatus:
    service: str
    sdk_package: str
    available: bool
    configured: bool


class GCPAgenticDataCloudClient:
    """Thin production adapter layer over Google Cloud SDKs for Agentic Data Cloud."""

    def __init__(self, config: BenchmarkConfig) -> None:
        self.config = config

    def check_readiness(self) -> list[GCPAdapterStatus]:
        checks = [
            ("BigQuery + BigLake Iceberg", "google.cloud.bigquery", bool(self.config.gcp_project)),
            ("Spanner + Spanner Graph", "google.cloud.spanner", bool(self.config.gcp_project and self.config.spanner_instance)),
            ("AlloyDB (pgvector/ScaNN)", "psycopg", bool(self.config.alloydb_dsn)),
            ("Knowledge Catalog (Dataplex)", "google.cloud.dataplex_v1", bool(self.config.gcp_project)),
        ]
        results: list[GCPAdapterStatus] = []
        for service, mod, configured in checks:
            try:
                __import__(mod)
                avail = True
            except ImportError:
                avail = False
            results.append(GCPAdapterStatus(service=service, sdk_package=mod, available=avail, configured=configured))
        return results

    def query_bigquery(self, sql: str) -> list[dict[str, Any]]:
        from google.cloud import bigquery  # type: ignore[import-not-found]

        client = bigquery.Client(project=self.config.gcp_project)
        job = client.query(sql)
        return [dict(row) for row in job.result()]

    def query_spanner_graph(self, gql: str) -> list[dict[str, Any]]:
        from google.cloud import spanner  # type: ignore[import-not-found]

        client = spanner.Client(project=self.config.gcp_project)
        instance = client.instance(self.config.spanner_instance)
        database = instance.database(self.config.spanner_database)
        with database.snapshot() as snapshot:
            results = snapshot.execute_sql(gql)
            cols = [f.name for f in results.fields]
            return [dict(zip(cols, row)) for row in results]

    def query_alloydb(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        import psycopg  # type: ignore[import-not-found]

        with psycopg.connect(self.config.alloydb_dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                cols = [d.name for d in cur.description or []]
                return [dict(zip(cols, row)) for row in cur.fetchall()]

    def search_knowledge_catalog(self, query: str, role: CallerRole = "ops_analyst") -> list[dict[str, Any]]:
        from google.cloud import dataplex_v1  # type: ignore[import-not-found]

        client = dataplex_v1.CatalogServiceClient()
        req = dataplex_v1.SearchEntriesRequest(
            name=f"projects/{self.config.gcp_project}/locations/global",
            query=query,
        )
        return [
            {"name": entry.dataplex_entry.name, "fqn": entry.dataplex_entry.fully_qualified_name, "role": role}
            for entry in client.search_entries(request=req)
        ]
