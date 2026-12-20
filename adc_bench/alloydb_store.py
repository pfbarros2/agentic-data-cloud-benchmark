"""Service 5: AlloyDB operational store with hybrid SQL + semantic vector search."""

from __future__ import annotations

import math
import re
import sqlite3
from typing import Any

import numpy as np

from adc_bench.config import BenchmarkConfig, CallerRole
from adc_bench.knowledge_catalog import KnowledgeCatalog, PolicyViolationError
from adc_bench.synthetic_data import SyntheticDataset

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class AlloyDBLocalStore:
    """Models AlloyDB operational tickets with pgvector-style semantic search + SQL."""

    def __init__(self, config: BenchmarkConfig, dataset: SyntheticDataset) -> None:
        self.config = config
        self.config.state_dir.mkdir(parents=True, exist_ok=True)
        if self.config.alloydb_db.exists():
            self.config.alloydb_db.unlink()
        self.conn = sqlite3.connect(str(self.config.alloydb_db))
        self.conn.row_factory = sqlite3.Row
        self._vocab: dict[str, int] = {}
        self._idf: np.ndarray = np.array([])
        self._vectors: list[tuple[dict[str, Any], np.ndarray]] = []
        self._load(dataset)

    def _tokenize(self, text: str) -> list[str]:
        return _TOKEN_RE.findall(text.lower())

    def _load(self, ds: SyntheticDataset) -> None:
        cur = self.conn.cursor()
        cur.executescript(
            """
            CREATE TABLE support_tickets (
                ticket_id TEXT PRIMARY KEY,
                tkt_order_key TEXT NOT NULL,
                priority TEXT NOT NULL,
                ticket_status TEXT NOT NULL,
                summary TEXT NOT NULL
            );
            """
        )
        cur.executemany(
            "INSERT INTO support_tickets VALUES (:ticket_id, :tkt_order_key, :priority, :ticket_status, :summary)",
            ds.support_tickets_alloydb,
        )
        self.conn.commit()

        # Build lightweight deterministic TF-IDF embedding index (local stand-in for AlloyDB pgvector / ScaNN)
        docs = [self._tokenize(t["summary"]) for t in ds.support_tickets_alloydb]
        vocab_list = sorted({tok for doc in docs for tok in doc})
        self._vocab = {tok: i for i, tok in enumerate(vocab_list)}
        n_docs = len(docs)
        df = np.zeros(len(vocab_list), dtype=np.float64)
        for doc in docs:
            for tok in set(doc):
                df[self._vocab[tok]] += 1.0
        self._idf = np.log((1.0 + n_docs) / (1.0 + df)) + 1.0

        self._vectors = []
        for ticket, doc in zip(ds.support_tickets_alloydb, docs):
            vec = self._embed_tokens(doc)
            self._vectors.append((ticket, vec))

    def _embed_tokens(self, tokens: list[str]) -> np.ndarray:
        vec = np.zeros(len(self._vocab), dtype=np.float64)
        for tok in tokens:
            idx = self._vocab.get(tok)
            if idx is not None:
                vec[idx] += 1.0
        vec = vec * self._idf
        norm = math.sqrt(float(np.dot(vec, vec)))
        return vec / norm if norm > 0 else vec

    def raw_schema_summary(self) -> dict[str, list[dict[str, str]]]:
        rows = self.conn.execute("PRAGMA table_info(support_tickets)").fetchall()
        return {"support_tickets": [{"column": r["name"], "type": r["type"]} for r in rows]}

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
                catalog.enforce_sql_policy(store="alloydb", sql=cleaned, role=role)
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

    def semantic_search_tickets(
        self,
        query: str,
        *,
        status_filter: str | None = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Hybrid semantic + structured filter search analogous to AlloyDB ScaNN / pgvector."""
        q_vec = self._embed_tokens(self._tokenize(query))
        scored: list[tuple[float, dict[str, Any]]] = []
        for ticket, t_vec in self._vectors:
            if status_filter and ticket["ticket_status"].upper() != status_filter.upper():
                continue
            sim = float(np.dot(q_vec, t_vec))
            if sim > 0.0:
                scored.append((round(sim, 4), ticket))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [{**t, "similarity_score": s} for s, t in scored[:top_k]]
