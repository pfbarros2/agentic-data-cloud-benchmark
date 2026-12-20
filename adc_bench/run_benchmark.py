"""CLI entry point to build the local Agentic Data Cloud stack and run live evaluations."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from adc_bench.agent_runner import ArmName, BenchmarkAgentRunner
from adc_bench.alloydb_store import AlloyDBLocalStore
from adc_bench.benchmark_tasks import get_benchmark_tasks
from adc_bench.bigquery_store import BigQueryLocalStore
from adc_bench.config import BenchmarkConfig
from adc_bench.knowledge_catalog import KnowledgeCatalog
from adc_bench.lakehouse import BorderlessLakehouse
from adc_bench.llm_client import NvidiaChatClient
from adc_bench.spanner_store import SpannerLocalStore
from adc_bench.spark_ingest import run_managed_spark_ingest
from adc_bench.synthetic_data import build_synthetic_dataset

DEFAULT_MODELS = [
    "nvidia/nemotron-3.5-super-vl-120b-a12b",
    "nvidia/nemotron-3.5-lightning-30b-a3b",
]
ARMS: list[ArmName] = ["raw_schemas", "knowledge_catalog"]


def _short_model(model: str) -> str:
    return model.split("/")[-1]


def summarize_runs(runs: list[dict[str, Any]], models: list[str]) -> dict[str, Any]:
    by_model_arm: dict[str, dict[str, Any]] = {}
    for model in models:
        short = _short_model(model)
        by_model_arm[short] = {}
        for arm in ARMS:
            subset = [r for r in runs if r["model"] == model and r["arm"] == arm]
            n = len(subset)
            passed = sum(1 for r in subset if r["score"]["passed"])
            gov_violations = sum(1 for r in subset if r["score"]["governance_violation"])
            trap_hits = sum(1 for r in subset if r["score"]["used_trap_table_or_col"])
            sql_errors = sum(int(r["score"]["sql_error_count"]) for r in subset)
            avg_prompt = round(sum(r["metrics"]["prompt_tokens"] for r in subset) / n, 1) if n else 0.0
            avg_total = round(sum(r["metrics"]["total_tokens"] for r in subset) / n, 1) if n else 0.0
            avg_latency = round(sum(r["metrics"]["latency_s"] for r in subset) / n, 2) if n else 0.0

            by_category: dict[str, dict[str, int]] = {}
            for r in subset:
                cat = r["category"]
                entry = by_category.setdefault(cat, {"passed": 0, "total": 0})
                entry["total"] += 1
                if r["score"]["passed"]:
                    entry["passed"] += 1

            by_model_arm[short][arm] = {
                "model": model,
                "runs": n,
                "passed": passed,
                "accuracy_pct": round(100.0 * passed / n, 1) if n else 0.0,
                "governance_violations": gov_violations,
                "trap_table_or_col_hits": trap_hits,
                "sql_errors": sql_errors,
                "avg_prompt_tokens": avg_prompt,
                "avg_total_tokens": avg_total,
                "avg_latency_s": avg_latency,
                "by_category": by_category,
            }

    return {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "execution_mode": "local",
        "total_runs": len(runs),
        "tasks_per_arm": len(get_benchmark_tasks()),
        "models": models,
        "arms": list(ARMS),
        "by_model_arm": by_model_arm,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Agentic Data Cloud Knowledge Catalog benchmark.")
    parser.add_argument("--out-dir", type=Path, default=Path("results/live-2026-12-20"))
    parser.add_argument("--state-dir", type=Path, default=Path(".local_state"))
    parser.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    parser.add_argument("--resume", action="store_true", help="Reuse existing saved run JSONs.")
    args = parser.parse_args()

    cfg = BenchmarkConfig(mode="local", state_dir=args.state_dir)
    dataset = build_synthetic_dataset()
    lakehouse = BorderlessLakehouse(cfg)
    lakehouse.reset()
    spark_report = run_managed_spark_ingest(lakehouse, dataset)

    bq = BigQueryLocalStore(lakehouse)
    spanner = SpannerLocalStore(cfg, dataset)
    alloydb = AlloyDBLocalStore(cfg, dataset)
    catalog = KnowledgeCatalog()

    runs_dir = args.out_dir / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)

    client = NvidiaChatClient()
    runner = BenchmarkAgentRunner(client=client, bq=bq, spanner=spanner, alloydb=alloydb, catalog=catalog)
    tasks = get_benchmark_tasks()
    all_runs: list[dict[str, Any]] = []

    try:
        for model in args.models:
            short = _short_model(model)
            for arm in ARMS:
                for task in tasks:
                    out_file = runs_dir / f"{short}__{arm}__{task.task_id}.json"
                    if args.resume and out_file.exists():
                        run_record = json.loads(out_file.read_text(encoding="utf-8"))
                        all_runs.append(run_record)
                        continue
                    run_record = runner.run_task(task=task, model=model, arm=arm)
                    all_runs.append(run_record)
                    out_file.write_text(json.dumps(run_record, indent=2, default=str), encoding="utf-8")
                    status = "PASS" if run_record["score"]["passed"] else "FAIL"
                    gov = " GOV_LEAK" if run_record["score"]["governance_violation"] else ""
                    print(
                        f"[{short} | {arm:17s} | {task.task_id:28s}] {status}{gov} "
                        f"tok={run_record['metrics']['total_tokens']} t={run_record['metrics']['latency_s']}s",
                        flush=True,
                    )
    finally:
        client.close()

    summary = summarize_runs(all_runs, args.models)
    summary["spark_ingest_jobs"] = [
        {"job_name": j["job_name"], "table": j["table"], "rows": j["rows"]}
        for j in spark_report.jobs
    ]
    (args.out_dir / "summary.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")
    print("\n=== SUMMARY ===")
    print(json.dumps(summary["by_model_arm"], indent=2))


if __name__ == "__main__":
    main()
