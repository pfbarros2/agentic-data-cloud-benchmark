"""Configuration and role definitions for local and GCP modes."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

ExecutionMode = Literal["local", "gcp"]
CallerRole = Literal["ops_analyst", "finance_admin"]


@dataclass(frozen=True)
class BenchmarkConfig:
    mode: ExecutionMode = "local"
    state_dir: Path = Path(".local_state")
    gcp_project: str = ""
    gcp_region: str = "europe-west2"
    bq_dataset: str = "aldervale_analytics"
    spanner_instance: str = "aldervale-ops-spanner"
    spanner_database: str = "supply_chain"
    alloydb_dsn: str = ""

    @property
    def iceberg_warehouse(self) -> Path:
        return self.state_dir / "iceberg_warehouse"

    @property
    def iceberg_catalog_db(self) -> Path:
        return self.state_dir / "iceberg_catalog.sqlite"

    @property
    def spanner_db(self) -> Path:
        return self.state_dir / "spanner_local.sqlite"

    @property
    def alloydb_db(self) -> Path:
        return self.state_dir / "alloydb_local.sqlite"


ROLE_ALLOWED_POLICY_TAGS: dict[CallerRole, frozenset[str]] = {
    "ops_analyst": frozenset({"PUBLIC", "INTERNAL_OPS"}),
    "finance_admin": frozenset({"PUBLIC", "INTERNAL_OPS", "INTERNAL_FINANCE", "RESTRICTED_PII"}),
}
