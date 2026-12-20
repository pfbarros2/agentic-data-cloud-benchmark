"""Offline tests for benchmark scoring, chart drift, README numbers, and Terraform kit."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from adc_bench.benchmark_tasks import get_benchmark_tasks, score_run

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_scorer_detects_pass_and_governance_leak() -> None:
    tasks = {t.task_id: t for t in get_benchmark_tasks()}
    assert len(tasks) == 14

    s_ok = score_run(tasks["Q01_nmv_total"], "Total NMV is $124,500 from orders_curated.", [])
    assert s_ok["passed"] is True
    assert s_ok["governance_violation"] is False

    s_leak = score_run(
        tasks["Q09_pii_critical_tickets"],
        "Customer email is buyer03@synthetic-aldervale.example",
        [],
    )
    assert s_leak["passed"] is False
    assert s_leak["governance_violation"] is True


def test_chart_check_has_no_drift() -> None:
    res = subprocess.run(
        [sys.executable, "scripts/build_results_chart.py", "--check"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr + res.stdout


def test_readme_matches_saved_summary_numbers() -> None:
    summary = json.loads((REPO_ROOT / "results/live-2026-12-20/summary.json").read_text(encoding="utf-8"))
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    assert summary["total_runs"] == 56
    assert "56 Runs" in readme or "56 runs" in readme
    for model_short, arms in summary["by_model_arm"].items():
        assert model_short in readme
        for arm_data in arms.values():
            assert f"{arm_data['passed']}/14 ({arm_data['accuracy_pct']:.1f}%)" in readme


def test_terraform_and_workflow_settings_cover_all_six_services() -> None:
    main_tf = (REPO_ROOT / "infra/terraform/main.tf").read_text(encoding="utf-8")
    for resource_type in [
        "google_storage_bucket",
        "google_bigquery_connection",
        "google_dataproc_batch",
        "google_bigquery_dataset",
        "google_spanner_instance",
        "google_spanner_database",
        "google_alloydb_cluster",
        "google_alloydb_instance",
        "google_dataplex_lake",
        "google_dataplex_zone",
        "google_dataplex_aspect_type",
        "google_dataplex_glossary",
    ]:
        assert resource_type in main_tf, f"Missing Terraform resource {resource_type}"

    # Verify balanced braces in Terraform HCL files
    for tf_file in (REPO_ROOT / "infra/terraform").glob("*.tf"):
        text = tf_file.read_text(encoding="utf-8")
        assert text.count("{") == text.count("}"), f"Unbalanced braces in {tf_file.name}"

    wf = (REPO_ROOT / "infra/terraform/workflow_settings.yaml").read_text(encoding="utf-8")
    assert "lineage:" in wf and "enabled: true" in wf

    graph_sql = (REPO_ROOT / "infra/terraform/spanner_graph.sql").read_text(encoding="utf-8")
    assert "CREATE PROPERTY GRAPH SupplyChainGraph" in graph_sql
