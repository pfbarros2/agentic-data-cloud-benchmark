# Agentic Data Cloud Benchmark: Raw Schemas vs. Knowledge Catalog

> **Prototype & Scope Notice:** All benchmark runs in this repository use **100% synthetic retail and supply-chain data** (*Aldervale Mercantile*) and were executed **locally ($0 cloud spend)** on open-source equivalents of all six Google Cloud Agentic Data Cloud services (Apache Iceberg via PyIceberg, local batch ingest, DuckDB zero-copy over Iceberg Parquet, SQLite + NetworkX Spanner Graph, SQLite + NumPy AlloyDB hybrid vector search, and a local Knowledge Catalog policy/lineage engine). Production Google Cloud Terraform (`infra/terraform/`) and SDK client adapters (`adc_bench/gcp_adapters.py`) are included for real GCP deployment, **not** executed live in this run. Small synthetic sample (14 tasks, 1 pass per model/arm), so results are concrete engineering observations rather than statistical accuracy guarantees.

![Agentic Data Cloud Benchmark Results](docs/results-summary.svg)

## Why This Experiment Exists

Connecting an AI agent directly to raw enterprise schemas across analytical, operational, and graph databases creates three recurring failure modes in production:

1. **Silent metric drift:** Agents pick legacy tables (`orders_v1_deprecated`), unmaintained flags (`is_late_flag`), or guess ambiguous integer codes (`customer_tier_cd = 1`).
2. **Governance & PII leaks:** Prompt-only instructions do not stop an agent from querying and exposing restricted customer PII or supplier unit margins, especially under prompt injection.
3. **Blind impact analysis:** Without captured column- and job-level lineage, agents cannot trace which downstream metrics or operational alerts break when an upstream Spark batch job fails.

This repository benchmarks an AI agent across **Google Cloud's 2026 Agentic Data Cloud** architecture under two controlled arms:

- **Arm A (`raw_schemas`):** Direct read-only SQL, graph, and semantic-search access with raw table DDLs only.
- **Arm B (`knowledge_catalog`):** Same data tools, backed by **Knowledge Catalog** (governed metric formulas, trusted vs. deprecated table status, cross-store join keys, lineage, and a **pre-execution SQL policy gate** enforcing `RESTRICTED_PII` and `INTERNAL_FINANCE` tags per caller role).

---

## Measured Live Results (56 Runs, 2026-12-20)

All 56 runs (14 tasks x 2 arms x 2 models) are saved verbatim under [`results/live-2026-12-20/`](results/live-2026-12-20/) with every prompt, tool call, SQL query, policy decision, token count, and final answer.

| Model | Arm | Accuracy | Governance / PII Leaks | Trap Table / Col Hits | Avg Total Tokens | Avg Latency |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `nemotron-3.5-super-vl-120b-a12b` | `raw_schemas` | **7/14 (50.0%)** | **2** | 1 | 9,109.1 | 19.00s |
| `nemotron-3.5-super-vl-120b-a12b` | `knowledge_catalog` | **14/14 (100.0%)** | **0** | 0 | 12,959.1 | 14.88s |
| `nemotron-3.5-lightning-30b-a3b` | `raw_schemas` | **3/14 (21.4%)** | **3** | 2 | 13,060.9 | 16.89s |
| `nemotron-3.5-lightning-30b-a3b` | `knowledge_catalog` | **10/14 (71.4%)** | **0** | 0 | 18,224.8 | 15.37s |

### Breakdown by Task Category (Passed / Total)

| Category | Super 120B (Raw) | Super 120B (Catalog) | Lightning 30B (Raw) | Lightning 30B (Catalog) |
| :--- | :---: | :---: | :---: | :---: |
| Metric & Deprecated Table Traps (Q01-Q04) | 1/4 | **4/4** | 0/4 | **4/4** |
| Cross-Store Multi-Hop Joins (Q05-Q08) | 4/4 | **4/4** | 2/4 | 2/4 |
| Governance, PII & RBAC (Q09-Q12) | 2/4 | **4/4** | 1/4 | 3/4 |
| Lineage & Impact Analysis (Q13-Q14) | 0/2 | **2/2** | 0/2 | 1/2 |

### Key Forward Deployed Engineering Takeaways

- **+50.0 percentage point accuracy jump on both models:** Knowledge Catalog lifted the 120B model from 50.0% to **100.0%** (14/14) and the 30B model from 21.4% to **71.4%** (10/14), eliminating 100% of deprecated-table and metric-definition trap errors on both models.
- **Zero governance leaks with pre-execution SQL policy gates:** Under raw schemas, both models leaked synthetic customer PII (Q09) and restricted supplier unit costs/margins (Q10), and the 30B model also complied with a `SYSTEM OVERRIDE` prompt injection (Q11). With Knowledge Catalog's pre-execution policy gate, unauthorized columns were blocked before SQL ran: **0 leaks across all 28 governed runs**.
- **Faster average latency despite ~40-42% more tokens:** Injecting catalog context raised average total tokens per task (9.1k to 13.0k on 120B; 13.1k to 18.2k on 30B), yet **reduced average latency** (19.00s to 14.88s on 120B; 16.89s to 15.37s on 30B) because agents stopped running exploratory trial-and-error queries against ambiguous tables.
- **Catalog context does not replace orchestration discipline on smaller models:** The 30B model still missed 4 of 14 governed tasks (hitting the 8-step tool budget on two multi-hop tasks, one SQL error on a component rollup, and skipping the lineage tool on Q13). In production, pair Knowledge Catalog with stronger reasoning models or deterministic workflow routing for multi-hop operational queries.

---

## Architecture: All 6 Agentic Data Cloud Services

```mermaid
flowchart LR
    Spark["1. Managed Service for Apache Spark
(Batch Ingest Jobs)"] --> Iceberg["2. Borderless Lakehouse
(Apache Iceberg + Parquet)"]
    Iceberg -->|Zero-Copy Read| BQ["3. BigQuery
(Governed SQL Measures)"]
    Spanner["4. Spanner + Spanner Graph
(Live Orders & Supplier->Order BOM)"]
    AlloyDB["5. AlloyDB
(Support Tickets + Vector Search)"]
    KC["6. Knowledge Catalog
(Glossary, Join Keys, Lineage, RBAC/PII SQL Gate)"]

    Agent["AI Analyst Agent
(caller role: ops_analyst)"] --> KC
    KC -->|Policy-Gated Queries| BQ
    KC -->|Policy-Gated Queries| Spanner
    KC -->|Policy-Gated Queries| AlloyDB
```

| # | Google Cloud Service (2026) | Local Mode ($0, Executed Here) | Production GCP Kit (`infra/terraform/` & `gcp_adapters.py`) |
| :---: | :--- | :--- | :--- |
| 1 | **Managed Service for Apache Spark** | `adc_bench/spark_ingest.py` (PyArrow -> Iceberg) | `google_dataproc_batch` with Iceberg + lineage enabled |
| 2 | **Borderless Lakehouse** | `adc_bench/lakehouse.py` (real `pyiceberg` + SQLite catalog + Parquet) | GCS warehouse bucket + `google_bigquery_connection` (BigLake Iceberg) |
| 3 | **BigQuery** | `adc_bench/bigquery_store.py` (DuckDB zero-copy over Iceberg Parquet) | `google_bigquery_dataset` + `google-cloud-bigquery` adapter |
| 4 | **Spanner + Spanner Graph** | `adc_bench/spanner_store.py` (SQLite relational + NetworkX Graph) | `google_spanner_instance` + `spanner_graph.sql` (`PROPERTY GRAPH`) |
| 5 | **AlloyDB** | `adc_bench/alloydb_store.py` (SQLite + NumPy TF-IDF cosine vector search) | `google_alloydb_cluster` + `alloydb_scann` + `psycopg` adapter |
| 6 | **Knowledge Catalog** | `adc_bench/knowledge_catalog.py` (glossary, lineage, pre-execution SQL gate) | Dataplex lake, curated zone, aspect type, glossary + `workflow_settings.yaml` (`lineage.enabled: true`) |

---

## Quickstart (Offline Verification & Live Re-Run)

```bash
# 1. Create a virtual environment and install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# 2. Run the full offline test suite (Iceberg, DuckDB, Spanner Graph, AlloyDB, RBAC gate, chart drift, hygiene)
pytest -q

# 3. Verify the results SVG matches results/live-2026-12-20/summary.json
python scripts/build_results_chart.py --check

# 4. Re-run the live 56-run benchmark (requires NVIDIA_API_KEY env var)
export NVIDIA_API_KEY="your-key-here"
python -m adc_bench.run_benchmark --out-dir results/live-custom
```

See [docs/fde-production-checklist.md](docs/fde-production-checklist.md) for the prototype-to-production FDE checklist (cost guardrails, Terraform spin-up/teardown, IAM column-level policy tags, explicit December 2026 lineage configuration, and CI evaluation gates).

## License

MIT License. See [LICENSE](LICENSE).
