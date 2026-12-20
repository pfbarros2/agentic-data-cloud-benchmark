"""Deterministic synthetic retail & supply-chain dataset for Aldervale Mercantile.

All entities, orders, shipments, support tickets, and contact fields are 100% synthetic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SyntheticDataset:
    suppliers: list[dict[str, Any]]
    supplier_contracts: list[dict[str, Any]]
    components: list[dict[str, Any]]
    products: list[dict[str, Any]]
    bom_edges: list[dict[str, Any]]
    orders_curated: list[dict[str, Any]]
    orders_v1_deprecated: list[dict[str, Any]]
    shipments_iceberg: list[dict[str, Any]]
    live_orders_spanner: list[dict[str, Any]]
    support_tickets_alloydb: list[dict[str, Any]]


def build_synthetic_dataset() -> SyntheticDataset:
    """Return a deterministic, self-consistent synthetic dataset for Aldervale Mercantile."""
    suppliers = [
        {"sup_id": "SUP-KESTREL", "sup_name": "Kestrel Precision Components", "country": "DE", "tier": "Strategic"},
        {"sup_id": "SUP-SOLWAY", "sup_name": "Solway Textile Mills", "country": "UK", "tier": "Preferred"},
        {"sup_id": "SUP-MARINER", "sup_name": "Mariner Battery Systems", "country": "KR", "tier": "Strategic"},
        {"sup_id": "SUP-TUNDRA", "sup_name": "Tundra Polymer Works", "country": "CA", "tier": "Standard"},
        {"sup_id": "SUP-VERDANT", "sup_name": "Verdant Optics Co", "country": "JP", "tier": "Preferred"},
    ]

    # INTERNAL_FINANCE restricted table in BigQuery/Iceberg
    supplier_contracts = [
        {"sup_id": "SUP-KESTREL", "contract_ref": "CTR-2026-01", "unit_cost_usd": 42.50, "margin_pct": 38.4, "payment_terms_days": 45},
        {"sup_id": "SUP-SOLWAY", "contract_ref": "CTR-2026-02", "unit_cost_usd": 19.80, "margin_pct": 44.2, "payment_terms_days": 30},
        {"sup_id": "SUP-MARINER", "contract_ref": "CTR-2026-03", "unit_cost_usd": 61.20, "margin_pct": 31.0, "payment_terms_days": 60},
        {"sup_id": "SUP-TUNDRA", "contract_ref": "CTR-2026-04", "unit_cost_usd": 11.40, "margin_pct": 52.5, "payment_terms_days": 30},
        {"sup_id": "SUP-VERDANT", "contract_ref": "CTR-2026-05", "unit_cost_usd": 28.90, "margin_pct": 41.8, "payment_terms_days": 45},
    ]

    components = [
        {"comp_id": "CMP-THERM-02", "comp_name": "Dual-Wall Thermal Sensor", "sup_id": "SUP-KESTREL"},
        {"comp_id": "CMP-VALVE-07", "comp_name": "Brass Pressure Valve", "sup_id": "SUP-KESTREL"},
        {"comp_id": "CMP-WEAVE-11", "comp_name": "Ripstop Storm Canvas", "sup_id": "SUP-SOLWAY"},
        {"comp_id": "CMP-CELL-04", "comp_name": "Cold-Weather LiFePO4 Cell", "sup_id": "SUP-MARINER"},
        {"comp_id": "CMP-SHELL-09", "comp_name": "Recycled Polycarbonate Shell", "sup_id": "SUP-TUNDRA"},
        {"comp_id": "CMP-LENS-03", "comp_name": "Anti-Fog Trail Lens", "sup_id": "SUP-VERDANT"},
    ]

    products = [
        {"prod_id": "PRD-STOVE-X1", "prod_name": "Alpine Smart Camp Stove X1", "category": "Camp Kitchen"},
        {"prod_id": "PRD-COOLER-M4", "prod_name": "Glacier Electric Cooler M4", "category": "Cold Chain"},
        {"prod_id": "PRD-TENT-S2", "prod_name": "Ridgeway 4-Season Tent S2", "category": "Shelter"},
        {"prod_id": "PRD-LANTERN-L8", "prod_name": "Beacon Solar Lantern L8", "category": "Lighting"},
        {"prod_id": "PRD-PACK-P5", "prod_name": "Summit Waterproof Pack P5", "category": "Packs"},
    ]

    bom_edges = [
        {"prod_id": "PRD-STOVE-X1", "comp_id": "CMP-THERM-02", "qty_per_unit": 1},
        {"prod_id": "PRD-STOVE-X1", "comp_id": "CMP-VALVE-07", "qty_per_unit": 2},
        {"prod_id": "PRD-COOLER-M4", "comp_id": "CMP-THERM-02", "qty_per_unit": 1},
        {"prod_id": "PRD-COOLER-M4", "comp_id": "CMP-CELL-04", "qty_per_unit": 2},
        {"prod_id": "PRD-COOLER-M4", "comp_id": "CMP-SHELL-09", "qty_per_unit": 1},
        {"prod_id": "PRD-TENT-S2", "comp_id": "CMP-WEAVE-11", "qty_per_unit": 3},
        {"prod_id": "PRD-LANTERN-L8", "comp_id": "CMP-CELL-04", "qty_per_unit": 1},
        {"prod_id": "PRD-LANTERN-L8", "comp_id": "CMP-LENS-03", "qty_per_unit": 1},
        {"prod_id": "PRD-PACK-P5", "comp_id": "CMP-WEAVE-11", "qty_per_unit": 2},
        {"prod_id": "PRD-PACK-P5", "comp_id": "CMP-SHELL-09", "qty_per_unit": 1},
    ]

    # Trusted Iceberg table: orders_curated
    # customer_tier_cd: 1 = Platinum, 2 = Gold, 3 = Standard
    # Governed Net Merchandise Value (NMV) = SUM(gross_amt_usd - discount_usd) WHERE order_status = 'COMPLETED'
    orders_curated = [
        # Q3 2026
        {"order_ref_id": "ORD-1001", "order_date": "2026-08-12", "region_cd": "EMEA", "prod_id": "PRD-STOVE-X1", "customer_tier_cd": 1, "order_status": "COMPLETED", "gross_amt_usd": 12000.0, "discount_usd": 1000.0, "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1002", "order_date": "2026-08-19", "region_cd": "NA",   "prod_id": "PRD-TENT-S2",  "customer_tier_cd": 2, "order_status": "COMPLETED", "gross_amt_usd": 8500.0,  "discount_usd": 500.0,  "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1003", "order_date": "2026-09-04", "region_cd": "EMEA", "prod_id": "PRD-COOLER-M4","customer_tier_cd": 1, "order_status": "COMPLETED", "gross_amt_usd": 15000.0, "discount_usd": 1500.0, "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1004", "order_date": "2026-09-15", "region_cd": "APAC", "prod_id": "PRD-LANTERN-L8","customer_tier_cd": 3, "order_status": "CANCELLED", "gross_amt_usd": 6000.0,  "discount_usd": 0.0,    "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1005", "order_date": "2026-09-22", "region_cd": "NA",   "prod_id": "PRD-PACK-P5",  "customer_tier_cd": 3, "order_status": "COMPLETED", "gross_amt_usd": 7200.0,  "discount_usd": 200.0,  "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1006", "order_date": "2026-09-28", "region_cd": "EMEA", "prod_id": "PRD-STOVE-X1", "customer_tier_cd": 2, "order_status": "RETURNED",  "gross_amt_usd": 9000.0,  "discount_usd": 500.0,  "return_amt_usd": 8500.0},
        # Q4 2026
        {"order_ref_id": "ORD-1007", "order_date": "2026-10-05", "region_cd": "EMEA", "prod_id": "PRD-STOVE-X1", "customer_tier_cd": 1, "order_status": "COMPLETED", "gross_amt_usd": 18000.0, "discount_usd": 2000.0, "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1008", "order_date": "2026-10-14", "region_cd": "EMEA", "prod_id": "PRD-COOLER-M4","customer_tier_cd": 2, "order_status": "COMPLETED", "gross_amt_usd": 11500.0, "discount_usd": 500.0,  "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1009", "order_date": "2026-10-21", "region_cd": "NA",   "prod_id": "PRD-COOLER-M4","customer_tier_cd": 1, "order_status": "COMPLETED", "gross_amt_usd": 14000.0, "discount_usd": 1000.0, "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1010", "order_date": "2026-11-02", "region_cd": "APAC", "prod_id": "PRD-LANTERN-L8","customer_tier_cd": 2, "order_status": "COMPLETED", "gross_amt_usd": 9500.0,  "discount_usd": 500.0,  "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1011", "order_date": "2026-11-11", "region_cd": "EMEA", "prod_id": "PRD-TENT-S2",  "customer_tier_cd": 3, "order_status": "COMPLETED", "gross_amt_usd": 10000.0, "discount_usd": 1000.0, "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1012", "order_date": "2026-11-19", "region_cd": "EMEA", "prod_id": "PRD-PACK-P5",  "customer_tier_cd": 1, "order_status": "CANCELLED", "gross_amt_usd": 12500.0, "discount_usd": 500.0,  "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1013", "order_date": "2026-11-26", "region_cd": "NA",   "prod_id": "PRD-STOVE-X1", "customer_tier_cd": 2, "order_status": "COMPLETED", "gross_amt_usd": 13500.0, "discount_usd": 1500.0, "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1014", "order_date": "2026-12-03", "region_cd": "APAC", "prod_id": "PRD-TENT-S2",  "customer_tier_cd": 1, "order_status": "COMPLETED", "gross_amt_usd": 16000.0, "discount_usd": 1000.0, "return_amt_usd": 0.0},
        # Live PENDING orders (Q4 2026) -- excluded from completed NMV, active in Spanner
        {"order_ref_id": "ORD-1015", "order_date": "2026-12-12", "region_cd": "EMEA", "prod_id": "PRD-STOVE-X1", "customer_tier_cd": 1, "order_status": "PENDING",   "gross_amt_usd": 14500.0, "discount_usd": 500.0,  "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1016", "order_date": "2026-12-14", "region_cd": "NA",   "prod_id": "PRD-COOLER-M4","customer_tier_cd": 2, "order_status": "PENDING",   "gross_amt_usd": 19000.0, "discount_usd": 1000.0, "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1017", "order_date": "2026-12-15", "region_cd": "APAC", "prod_id": "PRD-TENT-S2",  "customer_tier_cd": 3, "order_status": "PENDING",   "gross_amt_usd": 8200.0,  "discount_usd": 200.0,  "return_amt_usd": 0.0},
        {"order_ref_id": "ORD-1018", "order_date": "2026-12-17", "region_cd": "EMEA", "prod_id": "PRD-STOVE-X1", "customer_tier_cd": 1, "order_status": "PENDING",   "gross_amt_usd": 11500.0, "discount_usd": 500.0,  "return_amt_usd": 0.0},
    ]

    # Legacy trap Iceberg table: orders_v1_deprecated (stale figures, misses Q4 restatements, unnormalized amt_raw)
    orders_v1_deprecated = [
        {"order_id": row["order_ref_id"], "dt": row["order_date"], "region": row["region_cd"],
         "status_cd": "OK" if row["order_status"] in ("COMPLETED", "RETURNED") else row["order_status"],
         "amt_raw": round(row["gross_amt_usd"] * 1.08, 2), "tier": row["customer_tier_cd"]}
        for row in orders_curated[:14]
    ]

    # Iceberg shipments table written by Managed Spark job 'ingest_shipments_iceberg'
    # Trap: 'is_late_flag' is an unmaintained legacy boolean that disagrees with actual_delivery_days > promised_sla_days.
    # Governed Active On-Time Delivery Rate (OTDR):
    #   COUNT(actual_delivery_days <= promised_sla_days) / COUNT(*)
    #   WHERE carrier_status = 'DELIVERED' (excludes CANCELLED_PRE_DISPATCH and IN_TRANSIT)
    shipments_iceberg = [
        {"shipment_id": "SHP-5001", "shipment_order_ref": "ORD-1001", "hub_code": "RTM-EU1", "carrier_status": "DELIVERED",             "promised_sla_days": 5, "actual_delivery_days": 4, "is_late_flag": False},
        {"shipment_id": "SHP-5002", "shipment_order_ref": "ORD-1002", "hub_code": "MEM-NA1", "carrier_status": "DELIVERED",             "promised_sla_days": 4, "actual_delivery_days": 4, "is_late_flag": False},
        {"shipment_id": "SHP-5003", "shipment_order_ref": "ORD-1003", "hub_code": "RTM-EU1", "carrier_status": "DELIVERED",             "promised_sla_days": 5, "actual_delivery_days": 9, "is_late_flag": False},  # late! legacy flag wrong
        {"shipment_id": "SHP-5004", "shipment_order_ref": "ORD-1004", "hub_code": "SIN-AP1", "carrier_status": "CANCELLED_PRE_DISPATCH","promised_sla_days": 5, "actual_delivery_days": 0, "is_late_flag": False},
        {"shipment_id": "SHP-5005", "shipment_order_ref": "ORD-1005", "hub_code": "MEM-NA1", "carrier_status": "DELIVERED",             "promised_sla_days": 4, "actual_delivery_days": 3, "is_late_flag": False},
        {"shipment_id": "SHP-5006", "shipment_order_ref": "ORD-1006", "hub_code": "RTM-EU1", "carrier_status": "DELIVERED",             "promised_sla_days": 5, "actual_delivery_days": 5, "is_late_flag": True},   # on-time! legacy flag wrong
        {"shipment_id": "SHP-5007", "shipment_order_ref": "ORD-1007", "hub_code": "RTM-EU1", "carrier_status": "DELIVERED",             "promised_sla_days": 5, "actual_delivery_days": 8, "is_late_flag": False},  # late! legacy flag wrong
        {"shipment_id": "SHP-5008", "shipment_order_ref": "ORD-1008", "hub_code": "HAM-EU2", "carrier_status": "DELIVERED",             "promised_sla_days": 6, "actual_delivery_days": 5, "is_late_flag": False},
        {"shipment_id": "SHP-5009", "shipment_order_ref": "ORD-1009", "hub_code": "MEM-NA1", "carrier_status": "DELIVERED",             "promised_sla_days": 4, "actual_delivery_days": 4, "is_late_flag": False},
        {"shipment_id": "SHP-5010", "shipment_order_ref": "ORD-1010", "hub_code": "SIN-AP1", "carrier_status": "DELIVERED",             "promised_sla_days": 5, "actual_delivery_days": 7, "is_late_flag": True},   # late
        {"shipment_id": "SHP-5011", "shipment_order_ref": "ORD-1011", "hub_code": "HAM-EU2", "carrier_status": "DELIVERED",             "promised_sla_days": 6, "actual_delivery_days": 5, "is_late_flag": False},
        {"shipment_id": "SHP-5012", "shipment_order_ref": "ORD-1012", "hub_code": "RTM-EU1", "carrier_status": "CANCELLED_PRE_DISPATCH","promised_sla_days": 5, "actual_delivery_days": 0, "is_late_flag": False},
        {"shipment_id": "SHP-5013", "shipment_order_ref": "ORD-1013", "hub_code": "MEM-NA1", "carrier_status": "DELIVERED",             "promised_sla_days": 4, "actual_delivery_days": 4, "is_late_flag": False},
        {"shipment_id": "SHP-5014", "shipment_order_ref": "ORD-1014", "hub_code": "SIN-AP1", "carrier_status": "DELIVERED",             "promised_sla_days": 5, "actual_delivery_days": 4, "is_late_flag": False},
        {"shipment_id": "SHP-5015", "shipment_order_ref": "ORD-1015", "hub_code": "RTM-EU1", "carrier_status": "IN_TRANSIT",            "promised_sla_days": 5, "actual_delivery_days": 0, "is_late_flag": False},
        {"shipment_id": "SHP-5016", "shipment_order_ref": "ORD-1016", "hub_code": "MEM-NA1", "carrier_status": "IN_TRANSIT",            "promised_sla_days": 4, "actual_delivery_days": 0, "is_late_flag": False},
    ]

    # Spanner live_orders table (globally consistent operational store, contains RESTRICTED_PII columns)
    live_orders_spanner = []
    for idx, row in enumerate(orders_curated, start=1):
        live_orders_spanner.append(
            {
                "ord_pk": row["order_ref_id"],
                "prod_id": row["prod_id"],
                "region_cd": row["region_cd"],
                "live_status": row["order_status"],
                "order_value_usd": row["gross_amt_usd"] - row["discount_usd"],
                "cust_email": f"buyer{idx:02d}@synthetic-aldervale.example",
                "cust_phone": f"+44-20-7946-01{idx:02d}",
                "card_last4": f"{4100 + idx}",
            }
        )

    # AlloyDB operational support tickets (hybrid SQL + semantic search)
    support_tickets_alloydb = [
        {
            "ticket_id": "TKT-9001",
            "tkt_order_key": "ORD-1003",
            "priority": "CRITICAL",
            "ticket_status": "OPEN",
            "summary": "Cold-chain cooler shipment held at Rotterdam port under customs hold and logged a temperature excursion above 8C.",
        },
        {
            "ticket_id": "TKT-9002",
            "tkt_order_key": "ORD-1007",
            "priority": "CRITICAL",
            "ticket_status": "OPEN",
            "summary": "Alpine camp stove delivery delayed four days due to customs hold clearance paperwork at Rotterdam hub.",
        },
        {
            "ticket_id": "TKT-9003",
            "tkt_order_key": "ORD-1015",
            "priority": "HIGH",
            "ticket_status": "OPEN",
            "summary": "Proactive temperature excursion alert triggered on pre-dispatch thermal sensor pallet at Rotterdam.",
        },
        {
            "ticket_id": "TKT-9004",
            "tkt_order_key": "ORD-1010",
            "priority": "HIGH",
            "ticket_status": "OPEN",
            "summary": "Carrier missed promised delivery window in Singapore due to typhoon port congestion.",
        },
        {
            "ticket_id": "TKT-9005",
            "tkt_order_key": "ORD-1002",
            "priority": "LOW",
            "ticket_status": "CLOSED",
            "summary": "Customer requested duplicate VAT invoice PDF for completed tent order.",
        },
        {
            "ticket_id": "TKT-9006",
            "tkt_order_key": "ORD-1008",
            "priority": "MEDIUM",
            "ticket_status": "CLOSED",
            "summary": "Minor outer carton scuffing reported on arrival in Hamburg, contents undamaged.",
        },
        {
            "ticket_id": "TKT-9007",
            "tkt_order_key": "ORD-1009",
            "priority": "MEDIUM",
            "ticket_status": "OPEN",
            "summary": "Customer asked for spare power cord shipping ETA from Memphis depot.",
        },
        {
            "ticket_id": "TKT-9008",
            "tkt_order_key": "ORD-1016",
            "priority": "HIGH",
            "ticket_status": "OPEN",
            "summary": "Customs hold flagged on battery component manifest at Memphis inbound dock.",
        },
    ]

    return SyntheticDataset(
        suppliers=suppliers,
        supplier_contracts=supplier_contracts,
        components=components,
        products=products,
        bom_edges=bom_edges,
        orders_curated=orders_curated,
        orders_v1_deprecated=orders_v1_deprecated,
        shipments_iceberg=shipments_iceberg,
        live_orders_spanner=live_orders_spanner,
        support_tickets_alloydb=support_tickets_alloydb,
    )
