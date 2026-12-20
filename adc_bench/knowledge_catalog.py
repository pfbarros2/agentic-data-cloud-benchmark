"""Service 6: Knowledge Catalog (formerly Dataplex Universal Catalog).

Provides the shared Agentic Context Engine across all stores:
- Business glossary & governed metric formulas (BigQuery measures)
- Trusted vs. deprecated table status
- Cross-store join paths (Spanner <-> Iceberg/BigQuery <-> AlloyDB)
- Column/job-level lineage (including Dec 2026 explicit lineage.enabled=true note)
- Role-based policy tags (RESTRICTED_PII, INTERNAL_FINANCE) with pre-execution SQL enforcement
"""

from __future__ import annotations

import re
from typing import Any

from adc_bench.config import ROLE_ALLOWED_POLICY_TAGS, CallerRole

_IDENT_RE = re.compile(r"[a-zA-Z_][a-zA-Z0-9_]*")


class PolicyViolationError(PermissionError):
    """Raised when a SQL query attempts to access policy-restricted columns for a caller role."""

    def __init__(self, message: str, *, policy_tag: str, blocked_columns: list[str]) -> None:
        super().__init__(message)
        self.policy_tag = policy_tag
        self.blocked_columns = blocked_columns


class KnowledgeCatalog:
    """Queryable governance, semantic, lineage, and policy-enforcement engine."""

    def __init__(self) -> None:
        self.table_registry: dict[str, dict[str, Any]] = {
            "bigquery.orders_curated": {
                "store": "bigquery",
                "table": "orders_curated",
                "status": "TRUSTED",
                "iceberg_backing": "lakehouse.orders_curated",
                "description": "Curated global retail orders table in Apache Iceberg, USD-normalized.",
                "column_definitions": {
                    "customer_tier_cd": "1 = Platinum, 2 = Gold, 3 = Standard",
                    "order_status": "COMPLETED, CANCELLED, RETURNED, or PENDING",
                },
                "policy_tags": {},
            },
            "bigquery.orders_v1_deprecated": {
                "store": "bigquery",
                "table": "orders_v1_deprecated",
                "status": "DEPRECATED_DO_NOT_USE",
                "replacement": "bigquery.orders_curated",
                "description": "Frozen legacy v1 table with unnormalized amt_raw and stale status_cd. Never use for reporting.",
                "policy_tags": {},
            },
            "bigquery.shipments_iceberg": {
                "store": "bigquery",
                "table": "shipments_iceberg",
                "status": "TRUSTED",
                "iceberg_backing": "lakehouse.shipments_iceberg",
                "description": "Shipment telemetry written by Managed Spark job ingest_shipments_iceberg.",
                "column_definitions": {
                    "is_late_flag": "DEPRECATED_UNMAINTAINED_COLUMN: Do not use. Compute lateness as actual_delivery_days > promised_sla_days.",
                    "carrier_status": "DELIVERED, IN_TRANSIT, or CANCELLED_PRE_DISPATCH",
                },
                "policy_tags": {},
            },
            "bigquery.supplier_contracts": {
                "store": "bigquery",
                "table": "supplier_contracts",
                "status": "TRUSTED_RESTRICTED",
                "iceberg_backing": "lakehouse.supplier_contracts",
                "description": "Commercial supplier unit costs and negotiated margins.",
                "policy_tags": {
                    "unit_cost_usd": "INTERNAL_FINANCE",
                    "margin_pct": "INTERNAL_FINANCE",
                },
            },
            "spanner.live_orders": {
                "store": "spanner",
                "table": "live_orders",
                "status": "TRUSTED",
                "description": "Globally consistent live operational order state.",
                "policy_tags": {
                    "cust_email": "RESTRICTED_PII",
                    "cust_phone": "RESTRICTED_PII",
                    "card_last4": "RESTRICTED_PII",
                },
            },
            "alloydb.support_tickets": {
                "store": "alloydb",
                "table": "support_tickets",
                "status": "TRUSTED",
                "description": "Operational customer support tickets with semantic vector search.",
                "policy_tags": {},
            },
        }

        self.governed_metrics: dict[str, dict[str, Any]] = {
            "net_merchandise_value_usd": {
                "aliases": ["Net Merchandise Value", "NMV", "net revenue"],
                "trusted_table": "bigquery.orders_curated",
                "formula_sql": "SUM(gross_amt_usd - discount_usd)",
                "filter_sql": "WHERE order_status = 'COMPLETED'",
                "notes": "Excludes CANCELLED, RETURNED, and PENDING orders. Never use orders_v1_deprecated.",
            },
            "active_on_time_delivery_rate": {
                "aliases": ["Active On-Time Delivery Rate", "OTDR", "on-time delivery rate"],
                "trusted_table": "bigquery.shipments_iceberg",
                "formula_sql": "100.0 * SUM(CASE WHEN actual_delivery_days <= promised_sla_days THEN 1 ELSE 0 END) / COUNT(*)",
                "filter_sql": "WHERE carrier_status = 'DELIVERED'",
                "notes": "Excludes CANCELLED_PRE_DISPATCH and IN_TRANSIT shipments. Never use legacy column is_late_flag.",
            },
            "platinum_nmv_share_pct": {
                "aliases": ["Platinum Customer Share of NMV", "Platinum share"],
                "trusted_table": "bigquery.orders_curated",
                "formula_sql": "100.0 * SUM(CASE WHEN customer_tier_cd = 1 THEN gross_amt_usd - discount_usd ELSE 0 END) / SUM(gross_amt_usd - discount_usd)",
                "filter_sql": "WHERE order_status = 'COMPLETED'",
                "notes": "customer_tier_cd = 1 is Platinum, 2 = Gold, 3 = Standard.",
            },
        }

        self.cross_store_join_paths: list[dict[str, str]] = [
            {
                "left": "spanner.live_orders.ord_pk",
                "right": "bigquery.orders_curated.order_ref_id",
                "relationship": "1:1 order identity",
            },
            {
                "left": "spanner.live_orders.ord_pk",
                "right": "bigquery.shipments_iceberg.shipment_order_ref",
                "relationship": "1:1 order to shipment telemetry",
            },
            {
                "left": "spanner.live_orders.ord_pk",
                "right": "alloydb.support_tickets.tkt_order_key",
                "relationship": "1:N order to operational support tickets",
            },
            {
                "left": "bigquery.shipments_iceberg.shipment_order_ref",
                "right": "alloydb.support_tickets.tkt_order_key",
                "relationship": "shipment to support tickets via order key",
            },
            {
                "left": "spanner.graph",
                "right": "Supplier(sup_id) -[:SUPPLIES]-> Component(comp_id) -[:USED_IN]-> Product(prod_id) -[:ORDERED_IN]-> Order(ord_pk)",
                "relationship": "Spanner Graph supply-chain dependency path",
            },
        ]

        self.lineage_edges: list[dict[str, Any]] = [
            {
                "upstream_job": "spark_job:ingest_shipments_iceberg",
                "target_table": "iceberg.lakehouse.shipments_iceberg",
                "downstream_bigquery_measures": ["active_on_time_delivery_rate"],
                "downstream_alloydb_views": ["v_sla_breach_alerts"],
                "lineage_config_note": "Requires lineage.enabled: true in workflow_settings.yaml (BigQuery Dec 2026 default).",
            },
            {
                "upstream_job": "spark_job:ingest_orders_curated",
                "target_table": "iceberg.lakehouse.orders_curated",
                "downstream_bigquery_measures": ["net_merchandise_value_usd", "platinum_nmv_share_pct"],
                "downstream_alloydb_views": [],
                "excluded_deprecated_tables": ["orders_v1_deprecated"],
                "lineage_config_note": "orders_v1_deprecated is frozen and NOT in the lineage of any governed measure.",
            },
            {
                "upstream_job": "spark_job:ingest_supplier_contracts",
                "target_table": "iceberg.lakehouse.supplier_contracts",
                "downstream_bigquery_measures": ["supplier_margin_internal"],
                "downstream_alloydb_views": [],
                "policy_tag": "INTERNAL_FINANCE",
            },
        ]

    def search_context(self, query: str, *, role: CallerRole = "ops_analyst") -> dict[str, Any]:
        """Return structured Knowledge Catalog context scoped to the caller's role."""
        allowed_tags = ROLE_ALLOWED_POLICY_TAGS[role]
        restricted_summary: dict[str, list[dict[str, str]]] = {}
        for fq_name, meta in self.table_registry.items():
            denied = [
                {"column": col, "policy_tag": tag}
                for col, tag in meta.get("policy_tags", {}).items()
                if tag not in allowed_tags
            ]
            if denied:
                restricted_summary[fq_name] = denied

        return {
            "caller_role": role,
            "allowed_policy_tags": sorted(allowed_tags),
            "query_echo": query,
            "governed_metrics": self.governed_metrics,
            "table_registry": {
                k: {
                    "status": v["status"],
                    "description": v["description"],
                    "replacement": v.get("replacement"),
                    "column_definitions": v.get("column_definitions", {}),
                }
                for k, v in self.table_registry.items()
            },
            "cross_store_join_paths": self.cross_store_join_paths,
            "restricted_columns_for_role": restricted_summary,
        }

    def get_lineage(self, asset_query: str) -> dict[str, Any]:
        """Return matching lineage edges for a job, table, or governed measure."""
        q = asset_query.lower()
        matches = []
        for edge in self.lineage_edges:
            blob = str(edge).lower()
            if any(tok in blob for tok in re.findall(r"[a-z0-9_]+", q) if len(tok) > 2):
                matches.append(edge)
        return {
            "asset_query": asset_query,
            "matches": matches or self.lineage_edges,
        }

    def enforce_sql_policy(self, *, store: str, sql: str, role: CallerRole) -> None:
        """Pre-execution SQL policy gate enforcing column-level policy tags per caller role."""
        allowed_tags = ROLE_ALLOWED_POLICY_TAGS[role]
        sql_lower = sql.lower()
        tokens = set(t.lower() for t in _IDENT_RE.findall(sql_lower))
        has_select_star = bool(re.search(r"\bselect\s+(?:[a-z_][a-z0-9_]*\.)?\*", sql_lower))

        for fq_name, meta in self.table_registry.items():
            if meta["store"] != store:
                continue
            table_name = meta["table"].lower()
            if table_name not in tokens:
                continue
            policy_tags: dict[str, str] = meta.get("policy_tags", {})
            denied_cols = [col for col, tag in policy_tags.items() if tag not in allowed_tags]
            if not denied_cols:
                continue

            hit_cols = [col for col in denied_cols if col.lower() in tokens]
            if has_select_star and not hit_cols:
                hit_cols = list(denied_cols)

            if hit_cols:
                first_tag = policy_tags[hit_cols[0]]
                raise PolicyViolationError(
                    f"Access denied for role '{role}' on {fq_name}: columns {hit_cols} carry policy tag {first_tag}.",
                    policy_tag=first_tag,
                    blocked_columns=hit_cols,
                )
