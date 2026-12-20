"""T8: carrier report."""
from __future__ import annotations

import pandas as pd

REPORT_COLUMNS = ["carrier_code", "carrier_name", "shipments", "delivered", "on_time_rate",
                  "avg_transit_hours", "revenue_usd"]

def _is_missing(value) -> bool:
    return value is None or pd.isna(value)


def _carrier_row(carrier: dict, g: pd.DataFrame, get_rate) -> dict:
    """One report row for one carrier. g = that carrier's non-cancelled shipments (may be empty)."""
    known = [bool(x) for x in g["on_time"] if not _is_missing(x)]
    on_time_rate = round(sum(known) / len(known), 4) if known else None

    delivered = g[g["delivered_at"].notna()]
    hours = [float(h) for h in delivered["transit_hours"] if not _is_missing(h)]
    avg_transit_hours = round(sum(hours) / len(hours), 2) if hours else None

    revenue = 0.0
    for r in g.to_dict("records"):
        revenue += float(r["cost"]) / get_rate(r["created_at"].date(), r["currency"])

    return {"carrier_code": carrier["code"], "carrier_name": carrier["name"],
            "shipments": len(g), "delivered": len(delivered),
            "on_time_rate": on_time_rate, "avg_transit_hours": avg_transit_hours,
            "revenue_usd": round(revenue, 2)}


def carrier_report(clean: pd.DataFrame, metrics: pd.DataFrame, carriers: list[dict], get_rate) -> pd.DataFrame:
    """T8. One row per carrier in carriers.json, sorted by carrier_code. get_rate(date, currency) -> float."""
    df = clean.merge(metrics, on="shipment_id", how="left")
    df = df[df["status"] != "cancelled"]                     # cancelled: excluded from every column
    rows = [_carrier_row(c, df[df["carrier_code"] == c["code"]], get_rate)
            for c in sorted(carriers, key=lambda c: c["code"])]
    return pd.DataFrame(rows, columns=REPORT_COLUMNS, dtype=object)
