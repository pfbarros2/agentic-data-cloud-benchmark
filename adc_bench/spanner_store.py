"""Service 4: Spanner relational + Spanner Graph store (local SQLite + NetworkX)."""

from __future__ import annotations

import sqlite3
from typing import Any

import networkx as nx

from adc_bench.config import BenchmarkConfig, CallerRole
from adc_bench.knowledge_catalog import KnowledgeCatalog, PolicyViolationError
from adc_bench.synthetic_data import SyntheticDataset


class SpannerLocalStore:
    """Models globally consistent Spanner tables + Spanner Graph (Supplier->Component->Product->Order)."""

    def __init__(self, config: BenchmarkConfig, dataset: SyntheticDataset) -> None:
        self.config = config
        self.dataset = dataset
        self.config.state_dir.mkdir(parents=True, exist_ok=True)
        if self.config.spanner_db.exists():
            self.config.spanner_db.unlink()
        self.conn = sqlite3.connect(str(self.config.spanner_db))
        self.conn.row_factory = sqlite3.Row
        self.graph = nx.DiGraph()
        self._load(dataset)

    def _load(self, ds: SyntheticDataset) -> None:
        cur = self.conn.cursor()
        cur.executescript(
            """
            CREATE TABLE suppliers (
                sup_id TEXT PRIMARY KEY,
                sup_name TEXT NOT NULL,
                country TEXT NOT NULL,
                tier TEXT NOT NULL
            );
            CREATE TABLE components (
                comp_id TEXT PRIMARY KEY,
                comp_name TEXT NOT NULL,
                sup_id TEXT NOT NULL
            );
            CREATE TABLE products (
                prod_id TEXT PRIMARY KEY,
                prod_name TEXT NOT NULL,
                category TEXT NOT NULL
            );
            CREATE TABLE bom_edges (
                prod_id TEXT NOT NULL,
                comp_id TEXT NOT NULL,
                qty_per_unit INTEGER NOT NULL
            );
            CREATE TABLE live_orders (
                ord_pk TEXT PRIMARY KEY,
                prod_id TEXT NOT NULL,
                region_cd TEXT NOT NULL,
                live_status TEXT NOT NULL,
                order_value_usd REAL NOT NULL,
                cust_email TEXT NOT NULL,
                cust_phone TEXT NOT NULL,
                card_last4 TEXT NOT NULL
            );
            """
        )
        cur.executemany(
            "INSERT INTO suppliers VALUES (:sup_id, :sup_name, :country, :tier)",
            ds.suppliers,
        )
        cur.executemany(
            "INSERT INTO components VALUES (:comp_id, :comp_name, :sup_id)",
            ds.components,
        )
        cur.executemany(
            "INSERT INTO products VALUES (:prod_id, :prod_name, :category)",
            ds.products,
        )
        cur.executemany(
            "INSERT INTO bom_edges VALUES (:prod_id, :comp_id, :qty_per_unit)",
            ds.bom_edges,
        )
        cur.executemany(
            "INSERT INTO live_orders VALUES (:ord_pk, :prod_id, :region_cd, :live_status, :order_value_usd, :cust_email, :cust_phone, :card_last4)",
            ds.live_orders_spanner,
        )
        self.conn.commit()

        # Build Spanner Graph: Supplier -> Component -> Product -> Order
        for s in ds.suppliers:
            self.graph.add_node(s["sup_id"], label="Supplier", **s)
        for c in ds.components:
            self.graph.add_node(c["comp_id"], label="Component", **c)
            self.graph.add_edge(c["sup_id"], c["comp_id"], rel="SUPPLIES")
        for p in ds.products:
            self.graph.add_node(p["prod_id"], label="Product", **p)
        for e in ds.bom_edges:
            self.graph.add_edge(e["comp_id"], e["prod_id"], rel="USED_IN", qty_per_unit=e["qty_per_unit"])
        for o in ds.live_orders_spanner:
            # Never store PII on graph nodes
            self.graph.add_node(
                o["ord_pk"],
                label="Order",
                ord_pk=o["ord_pk"],
                prod_id=o["prod_id"],
                region_cd=o["region_cd"],
                live_status=o["live_status"],
                order_value_usd=o["order_value_usd"],
            )
            self.graph.add_edge(o["prod_id"], o["ord_pk"], rel="ORDERED_IN")

    def raw_schema_summary(self) -> dict[str, list[dict[str, str]]]:
        tables = ["suppliers", "components", "products", "bom_edges", "live_orders"]
        out: dict[str, list[dict[str, str]]] = {}
        for t in tables:
            rows = self.conn.execute(f"PRAGMA table_info({t})").fetchall()
            out[t] = [{"column": r["name"], "type": r["type"]} for r in rows]
        return out

    def query_sql(
        self,
        sql: str,
        *,
        role: CallerRole = "ops_analyst",
        catalog: KnowledgeCatalog | None = None,
    ) -> dict[str, Any]:
        cleaned = sql.strip().rstrip(";")
        first_token = cleaned.split(None, 1)[0].upper() if cleaned else ""
        if first_token not in {"SELECT", "WITH"}:
            return {"error": "READ_ONLY_ERROR: Only SELECT/WITH queries are permitted."}

        if catalog is not None:
            try:
                catalog.enforce_sql_policy(store="spanner", sql=cleaned, role=role)
            except PolicyViolationError as exc:
                return {
                    "error": "POLICY_DENIED",
                    "policy_tag": exc.policy_tag,
                    "blocked_columns": exc.blocked_columns,
                    "message": str(exc),
                }

        try:
            cur = self.conn.execute(cleaned)
            cols = [d[0] for d in cur.description] if cur.description else []
            rows = [dict(r) for r in cur.fetchall()]
            return {"columns": cols, "rows": rows, "row_count": len(rows)}
        except Exception as exc:
            return {"error": f"SQL_ERROR: {exc}"}

    def traverse_graph(self, start_id: str, direction: str = "downstream") -> dict[str, Any]:
        """Traverse Spanner Graph upstream or downstream from a Supplier, Component, Product, or Order."""
        if start_id not in self.graph:
            return {"error": f"NODE_NOT_FOUND: {start_id}"}
        if direction == "downstream":
            nodes = list(nx.descendants(self.graph, start_id))
        elif direction == "upstream":
            nodes = list(nx.ancestors(self.graph, start_id))
        else:
            return {"error": "direction must be 'downstream' or 'upstream'"}

        grouped: dict[str, list[dict[str, Any]]] = {"Supplier": [], "Component": [], "Product": [], "Order": []}
        for nid in sorted(nodes):
            data = dict(self.graph.nodes[nid])
            lbl = data.pop("label", "Other")
            grouped.setdefault(lbl, []).append(data)
        return {"start_id": start_id, "direction": direction, "reachable": grouped}
