# Forward Deployed Engineering (FDE): Prototype-to-Production Checklist

Moving an Agentic Data Cloud prototype from a local benchmark to a production Google Cloud environment requires closing five operational gaps that demos routinely skip.

## 1. Cost Guardrails & Clean Teardown
- **Spanner & AlloyDB bill by the hour** even when idle. In non-production environments, start Spanner at `100` processing units and AlloyDB at a single `2 vCPU` primary instance, and automate `terraform destroy` in CI after benchmark runs.
- **BigQuery slot & byte caps:** Enforce `maximum_bytes_billed` on every agent-issued BigQuery query job so a runaway cross-join over Apache Iceberg partitions cannot spike spend.
- **Serverless Spark autoscaling:** Run Managed Service for Apache Spark as ephemeral batch jobs rather than long-lived clusters, writing directly to GCS Apache Iceberg tables.

## 2. Deterministic Governance (Never Prompt-Only Security)
- **Enforce policy tags before SQL executes:** As measured in this benchmark, relying on system prompts alone still leaked synthetic PII and finance unit costs on both 120B and 30B models when connected to raw schemas, and the 30B model succumbed to a prompt injection.
- **Map Knowledge Catalog policy tags to IAM / BigQuery column-level security:** Bind `RESTRICTED_PII` and `INTERNAL_FINANCE` to Knowledge Catalog taxonomies and least-privilege service accounts per caller role (`ops_analyst` vs `finance_admin`).
- **Block `SELECT *` on sensitive tables:** Require explicit column projection or policy-enforced views.

## 3. Explicit Lineage Capture
- **Enable lineage explicitly:** Set `lineage.enabled: true` in `workflow_settings.yaml` (and `spark.dataproc.lineage.enabled=true` on Managed Spark batches) so BigQuery measures, Iceberg tables, and downstream AlloyDB views stay connected in Knowledge Catalog.
- **Quarantine deprecated tables:** Tag legacy tables (`orders_v1_deprecated`) as `DEPRECATED_DO_NOT_USE` in Knowledge Catalog aspects and remove agent read permissions where possible.

## 4. Continuous Evaluation Gates in CI
- **Known-answer regression suite:** Run a versioned set of metric, multi-hop join, RBAC/PII, and lineage prompts on every catalog update or model swap.
- **Hard fail on any governance violation:** A single PII or restricted-column leak must fail the release pipeline regardless of overall accuracy score.
- **Track token & latency budgets:** Monitor prompt token growth from catalog context injection alongside end-to-end latency (in our benchmark, Knowledge Catalog added ~40-42% total tokens per task while *reducing* average latency by 9-22% by eliminating exploratory dead-end queries).

## 5. Production Observability & Rollback
- **Log every agent tool call and generated SQL** with caller role, policy decision, bytes scanned, and latency, redacting restricted values before writing traces.
- **Version Knowledge Catalog definitions in Git** alongside Terraform so metric formula changes go through code review and can be rolled back atomically.
