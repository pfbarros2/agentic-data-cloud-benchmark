"""Service 1: Managed Service for Apache Spark (local batch ingest into Apache Iceberg).

In production GCP, this runs as a serverless Dataproc / Managed Service for Apache Spark batch job
writing directly to the Borderless Lakehouse Iceberg catalog on GCS.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from adc_bench.lakehouse import BorderlessLakehouse
from adc_bench.synthetic_data import SyntheticDataset


@dataclass(frozen=True)
class SparkBatchReport:
    jobs: list[dict[str, Any]]


def run_managed_spark_ingest(
    lakehouse: BorderlessLakehouse,
    dataset: SyntheticDataset,
) -> SparkBatchReport:
    """Execute deterministic batch ingest jobs writing all four Iceberg tables."""
    jobs = [
        {
            "job_name": "ingest_orders_curated",
            "engine": "local-pyarrow-iceberg (GCP: Managed Service for Apache Spark)",
            **lakehouse.write_table("orders_curated", dataset.orders_curated),
        },
        {
            "job_name": "legacy_orders_v1_snapshot",
            "engine": "frozen-legacy-snapshot (deprecated)",
            **lakehouse.write_table("orders_v1_deprecated", dataset.orders_v1_deprecated),
        },
        {
            "job_name": "ingest_shipments_iceberg",
            "engine": "local-pyarrow-iceberg (GCP: Managed Service for Apache Spark)",
            **lakehouse.write_table("shipments_iceberg", dataset.shipments_iceberg),
        },
        {
            "job_name": "ingest_supplier_contracts",
            "engine": "local-pyarrow-iceberg (GCP: Managed Service for Apache Spark)",
            **lakehouse.write_table("supplier_contracts", dataset.supplier_contracts),
        },
    ]
    return SparkBatchReport(jobs=jobs)
