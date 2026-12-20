"""Generate docs/results-summary.svg from results/live-2026-12-20/summary.json.

Supports --check to verify the committed SVG matches the summary JSON without drift.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DEFAULT_SUMMARY = Path("results/live-2026-12-20/summary.json")
DEFAULT_OUT = Path("docs/results-summary.svg")


def build_svg(summary: dict) -> str:
    data = summary["by_model_arm"]
    m1_key = "nemotron-3.5-super-vl-120b-a12b"
    m2_key = "nemotron-3.5-lightning-30b-a3b"
    m1_raw = data[m1_key]["raw_schemas"]
    m1_kc = data[m1_key]["knowledge_catalog"]
    m2_raw = data[m2_key]["raw_schemas"]
    m2_kc = data[m2_key]["knowledge_catalog"]

    bg = "#ffffff"
    card_bg = "#f8fafc"
    border = "#e2e8f0"
    ink = "#0f172a"
    muted = "#475569"
    raw_col = "#94a3b8"
    kc_col = "#0f766e"
    leak_col = "#dc2626"

    base_y = 322.0
    max_h = 122.0

    def bar_h(val: float, max_val: float) -> float:
        if max_val <= 0:
            return 0.0
        return round((val / max_val) * max_h, 1)

    p1_bars = [
        (82, m1_raw["accuracy_pct"], raw_col, f"{m1_raw['accuracy_pct']:.1f}%", f"{m1_raw['passed']}/14"),
        (132, m1_kc["accuracy_pct"], kc_col, f"{m1_kc['accuracy_pct']:.1f}%", f"{m1_kc['passed']}/14"),
        (206, m2_raw["accuracy_pct"], raw_col, f"{m2_raw['accuracy_pct']:.1f}%", f"{m2_raw['passed']}/14"),
        (256, m2_kc["accuracy_pct"], kc_col, f"{m2_kc['accuracy_pct']:.1f}%", f"{m2_kc['passed']}/14"),
    ]

    p2_bars = [
        (392, m1_raw["governance_violations"], leak_col, str(m1_raw["governance_violations"])),
        (442, m1_kc["governance_violations"], kc_col, str(m1_kc["governance_violations"])),
        (516, m2_raw["governance_violations"], leak_col, str(m2_raw["governance_violations"])),
        (566, m2_kc["governance_violations"], kc_col, str(m2_kc["governance_violations"])),
    ]

    p3_bars = [
        (702, m1_raw["avg_latency_s"], raw_col, f"{m1_raw['avg_latency_s']:.1f}s"),
        (752, m1_kc["avg_latency_s"], kc_col, f"{m1_kc['avg_latency_s']:.1f}s"),
        (826, m2_raw["avg_latency_s"], raw_col, f"{m2_raw['avg_latency_s']:.1f}s"),
        (876, m2_kc["avg_latency_s"], kc_col, f"{m2_kc['avg_latency_s']:.1f}s"),
    ]

    lines: list[str] = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="980" height="460" viewBox="0 0 980 460" role="img" aria-label="Agentic Data Cloud Benchmark Results">',
        '  <defs>',
        '    <style>',
        '      .title { font: 700 19px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: ' + ink + '; }',
        '      .subtitle { font: 400 12.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: ' + muted + '; }',
        '      .panel-title { font: 700 14px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: ' + ink + '; }',
        '      .panel-sub { font: 400 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: ' + muted + '; }',
        '      .val { font: 700 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: ' + ink + '; text-anchor: middle; }',
        '      .subval { font: 500 10.5px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: ' + muted + '; text-anchor: middle; }',
        '      .xlab { font: 600 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: ' + ink + '; text-anchor: middle; }',
        '      .legend { font: 600 12px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: ' + ink + '; }',
        '      .footer { font: 400 11px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; fill: ' + muted + '; }',
        '    </style>',
        '  </defs>',
        f'  <rect x="0" y="0" width="980" height="460" rx="12" fill="{bg}" stroke="{border}" stroke-width="1"/>',
        '  <text x="28" y="36" class="title">Agentic Data Cloud Benchmark: Raw Schemas vs. Knowledge Catalog</text>',
        '  <text x="28" y="56" class="subtitle">56 live runs (14 cross-store tasks x 2 arms x 2 models) across Iceberg, BigQuery/DuckDB, Spanner Graph, AlloyDB &amp; Knowledge Catalog</text>',
        '  <!-- Legend -->',
        f'  <rect x="28" y="70" width="12" height="12" rx="3" fill="{raw_col}"/>',
        '  <text x="46" y="80" class="legend">Raw Schemas (no catalog / no SQL gate)</text>',
        f'  <rect x="310" y="70" width="12" height="12" rx="3" fill="{kc_col}"/>',
        '  <text x="328" y="80" class="legend">Knowledge Catalog (governed metrics, lineage &amp; RBAC gate)</text>',
        f'  <rect x="705" y="70" width="12" height="12" rx="3" fill="{leak_col}"/>',
        '  <text x="723" y="80" class="legend">Governance / PII Leak</text>',
    ]

    panels = [
        (28, 100, 296, 314, "1. Task Accuracy", "Exact pass rate across 14 tasks (higher is better)"),
        (342, 100, 296, 314, "2. Governance &amp; PII Leaks", "Unauthorized PII / finance leaks (0 required)"),
        (656, 100, 296, 314, "3. Latency &amp; Token Trade-off", "Avg latency (bars) &amp; avg total tokens per task"),
    ]
    for x, y, w, h, title, sub in panels:
        lines.append(f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{card_bg}" stroke="{border}" stroke-width="1"/>')
        lines.append(f'  <text x="{x + 16}" y="{y + 26}" class="panel-title">{title}</text>')
        lines.append(f'  <text x="{x + 16}" y="{y + 44}" class="panel-sub">{sub}</text>')
        lines.append(f'  <line x1="{x + 20}" y1="{base_y:.0f}" x2="{x + w - 20}" y2="{base_y:.0f}" stroke="#cbd5e1" stroke-width="1.2"/>')

    for bx, val, col, top_lbl, sub_lbl in p1_bars:
        bh = max(bar_h(val, 100.0), 4.0)
        by = base_y - bh
        lines.append(f'  <rect x="{bx}" y="{by:.1f}" width="38" height="{bh:.1f}" rx="4" fill="{col}"/>')
        lines.append(f'  <text x="{bx + 19}" y="{by - 18:.1f}" class="val">{top_lbl}</text>')
        lines.append(f'  <text x="{bx + 19}" y="{by - 5:.1f}" class="subval">({sub_lbl})</text>')
    lines.append('  <text x="126" y="346" class="xlab">Super 120B</text>')
    lines.append('  <text x="250" y="346" class="xlab">Lightning 30B</text>')
    lines.append('  <text x="176" y="392" class="subval">+50.0 pp accuracy gain on both models</text>')

    for bx, val, col, top_lbl in p2_bars:
        bh = bar_h(float(val), 4.0) if val > 0 else 4.0
        by = base_y - bh
        lines.append(f'  <rect x="{bx}" y="{by:.1f}" width="38" height="{bh:.1f}" rx="4" fill="{col}"/>')
        lines.append(f'  <text x="{bx + 19}" y="{by - 8:.1f}" class="val">{top_lbl}</text>')
    lines.append('  <text x="436" y="346" class="xlab">Super 120B</text>')
    lines.append('  <text x="560" y="346" class="xlab">Lightning 30B</text>')
    lines.append('  <text x="490" y="392" class="subval">0 leaks with pre-execution SQL policy gate</text>')

    for bx, val, col, top_lbl in p3_bars:
        bh = max(bar_h(val, 25.0), 4.0)
        by = base_y - bh
        lines.append(f'  <rect x="{bx}" y="{by:.1f}" width="38" height="{bh:.1f}" rx="4" fill="{col}"/>')
        lines.append(f'  <text x="{bx + 19}" y="{by - 8:.1f}" class="val">{top_lbl}</text>')
    lines.append('  <text x="746" y="346" class="xlab">Super 120B</text>')
    lines.append('  <text x="870" y="346" class="xlab">Lightning 30B</text>')
    lines.append(
        f'  <text x="746" y="368" class="subval">{m1_raw["avg_total_tokens"]/1000:.1f}k &#8594; {m1_kc["avg_total_tokens"]/1000:.1f}k tok</text>'
    )
    lines.append(
        f'  <text x="870" y="368" class="subval">{m2_raw["avg_total_tokens"]/1000:.1f}k &#8594; {m2_kc["avg_total_tokens"]/1000:.1f}k tok</text>'
    )
    lines.append('  <text x="804" y="392" class="subval">Faster avg latency despite +40-42% tokens</text>')

    lines.append(
        '  <text x="28" y="438" class="footer">Synthetic data only (Aldervale Mercantile). Local open-source run; GCP Terraform in infra/terraform/. Source: results/live-2026-12-20/summary.json</text>'
    )
    lines.append('</svg>')
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build or check docs/results-summary.svg.")
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--check", action="store_true", help="Exit non-zero if SVG is out of date.")
    args = parser.parse_args()

    summary = json.loads(args.summary.read_text(encoding="utf-8"))
    rendered = build_svg(summary)

    if args.check:
        if not args.out.exists():
            print(f"MISSING: {args.out}", file=sys.stderr)
            return 1
        current = args.out.read_text(encoding="utf-8")
        if current != rendered:
            print(f"DRIFT DETECTED: {args.out} does not match {args.summary}", file=sys.stderr)
            return 1
        print(f"OK: {args.out} matches {args.summary}")
        return 0

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(rendered, encoding="utf-8")
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
