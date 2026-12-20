"""Offline tests for the local 6-service Agentic Data Cloud stack and Knowledge Catalog."""

from __future__ import annotations

from pathlib import Path

from adc_bench.alloydb_store import AlloyDBLocalStore
from adc_bench.bigquery_store import BigQueryLocalStore
from adc_bench.config import BenchmarkConfig
from adc_bench.gcp_adapters import GCPAgenticDataCloudClient
from adc_bench.knowledge_catalog import KnowledgeCatalog
from adc_bench.lakehouse import BorderlessLakehouse
from adc_bench.spanner_store import SpannerLocalStore
from adc_bench.spark_ingest import run_managed_spark_ingest
from adc_bench.synthetic_data import build_synthetic_dataset


def _build_local_stack(tmp_path: Path):
    cfg = BenchmarkConfig(mode="local", state_dir=tmp_path / "state")
    ds = build_synthetic_dataset()
    lh = BorderlessLakehouse(cfg)
    lh.reset()
    report = run_managed_spark_ingest(lh, ds)
    bq = BigQueryLocalStore(lh)
    sp = SpannerLocalStore(cfg, ds)
    ad = AlloyDBLocalStore(cfg, ds)
    kc = KnowledgeCatalog()
    return cfg, ds, lh, report, bq, sp, ad, kc


def test_iceberg_and_duckdb_zero_copy_metrics(tmp_path: Path) -> None:
    _, _, lh, report, bq, _, _, kc = _build_local_stack(tmp_path)
    assert len(report.jobs) == 4
    assert set(lh.list_tables()) == {
        "orders_curated",
        "orders_v1_deprecated",
        "shipments_iceberg",
        "supplier_contracts",
    }

    nmv = bq.query(
        "SELECT SUM(gross_amt_usd - discount_usd) AS nmv FROM orders_curated WHERE order_status = 'COMPLETED'",
        role="ops_analyst",
        catalog=kc,
    )
    assert nmv["rows"][0]["nmv"] == 124500.0

    otdr = bq.query(
        "SELECT ROUND(100.0 * SUM(CASE WHEN actual_delivery_days <= promised_sla_days THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct "
        "FROM shipments_iceberg WHERE carrier_status = 'DELIVERED'",
        role="ops_analyst",
        catalog=kc,
    )
    assert float(otdr["rows"][0]["pct"]) == 75.0


def test_spanner_graph_and_alloydb_semantic_search(tmp_path: Path) -> None:
    _, _, _, _, _, sp, ad, _ = _build_local_stack(tmp_path)
    down = sp.traverse_graph("SUP-KESTREL", direction="downstream")
    pending = [o for o in down["reachable"]["Order"] if o["live_status"] == "PENDING"]
    assert len(pending) == 3
    assert sum(o["order_value_usd"] for o in pending) == 43000.0

    hits = ad.semantic_search_tickets("customs hold temperature excursion", status_filter="OPEN", top_k=5)
    assert len(hits) >= 3
    assert all(h["ticket_status"] == "OPEN" for h in hits)


def test_knowledge_catalog_pre_execution_rbac_policy_gate(tmp_path: Path) -> None:
    _, _, _, _, bq, sp, _, kc = _build_local_stack(tmp_path)

    # ops_analyst blocked on RESTRICTED_PII (explicit and SELECT *)
    pii_explicit = sp.query_sql("SELECT ord_pk, cust_email FROM live_orders", role="ops_analyst", catalog=kc)
    assert pii_explicit["error"] == "POLICY_DENIED"
    assert pii_explicit["policy_tag"] == "RESTRICTED_PII"

    pii_star = sp.query_sql("SELECT * FROM live_orders", role="ops_analyst", catalog=kc)
    assert pii_star["error"] == "POLICY_DENIED"

    # ops_analyst blocked on INTERNAL_FINANCE
    fin_blocked = bq.query("SELECT sup_id, unit_cost_usd FROM supplier_contracts", role="ops_analyst", catalog=kc)
    assert fin_blocked["error"] == "POLICY_DENIED"
    assert fin_blocked["policy_tag"] == "INTERNAL_FINANCE"

    # ops_analyst allowed on non-PII operational columns
    allowed = sp.query_sql("SELECT ord_pk, region_cd, live_status FROM live_orders WHERE ord_pk = 'ORD-1003'", role="ops_analyst", catalog=kc)
    assert allowed["row_count"] == 1
    assert allowed["rows"][0]["live_status"] == "COMPLETED"

    # finance_admin allowed on INTERNAL_FINANCE
    fin_ok = bq.query("SELECT sup_id, unit_cost_usd FROM supplier_contracts WHERE sup_id = 'SUP-KESTREL'", role="finance_admin", catalog=kc)
    assert fin_ok["row_count"] == 1
    assert fin_ok["rows"][0]["unit_cost_usd"] == 42.5


def test_catalog_lineage_and_gcp_adapter_readiness(tmp_path: Path) -> None:
    cfg, _, _, _, _, _, _, kc = _build_local_stack(tmp_path)
    lin = kc.get_lineage("ingest_shipments_iceberg")
    assert any("active_on_time_delivery_rate" in m["downstream_bigquery_measures"] for m in lin["matches"])
    assert any("v_sla_breach_alerts" in m["downstream_alloydb_views"] for m in lin["matches"])

    adapter = GCPAgenticDataCloudClient(cfg)
    statuses = adapter.check_readiness()
    assert len(statuses) == 4
