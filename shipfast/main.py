"""T10: the pipeline.

    python -m shipfast.main --data data --out out --api-url http://localhost:8000 --api-key dev-key [--dsn ...]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import pandas as pd

from .api import ApiClient
from .cleaning import clean_shipments, load_reference, read_shipments
from .events import delivery_metrics, read_events
from .load import load_shipments
from .report import carrier_report

CLEAN_FORMATS = {"created_at": "datetime", "updated_at": "datetime", "promised_date": "date",
                 "weight_kg": ".3f", "cost": ".2f"}
METRIC_FORMATS = {"delivered_at": "datetime", "transit_hours": ".2f", "on_time": "bool"}
REPORT_FORMATS = {"on_time_rate": ".4f", "avg_transit_hours": ".2f", "revenue_usd": ".2f"}


def _fmt(value, kind=None) -> str:
    """One value -> its text in the output CSV. None/NaN/NaT -> empty."""
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return ""
    if kind == "datetime":
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if kind == "date":
        return value.strftime("%Y-%m-%d")
    if kind == "bool":
        return "true" if value else "false"
    if kind:
        return format(value, kind)          # ".2f", ".3f", ".4f"
    return str(value)


def write_csv(df: pd.DataFrame, path, formats: dict) -> None:
    """Turn every value into its text first, then write the CSV."""
    text = pd.DataFrame({c: [_fmt(v, formats.get(c)) for v in df[c]] for c in df.columns}, columns=df.columns)
    text.to_csv(path, index=False, encoding="utf-8", lineterminator="\n")

def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--api-url", required=True)
    ap.add_argument("--api-key", required=True)
    ap.add_argument("--dsn", help="optional: also load the clean shipments into PostgreSQL")
    a = ap.parse_args(argv)
    data = pathlib.Path(a.data)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    # 1. reference data + shipments -> clean (T4)
    carriers, cities = load_reference(data)
    raw = read_shipments(data / "shipments.csv")
    clean, rejects = clean_shipments(raw, carriers, cities)
    # 2. events -> delivery metrics (T5, T6)
    events, event_stats = read_events(data / "events")
    metrics = delivery_metrics(clean, events)
    # 3. carrier report with rates from the API (T7, T8)
    api = ApiClient(a.api_url, a.api_key)
    report = carrier_report(clean, metrics, carriers, api.get_rate)
    # 4. all customers (T7)
    customers = api.get_all_customers()
    # 5. optional: load into PostgreSQL (T9)
    if a.dsn:
        load_shipments(clean, a.dsn)

    write_csv(clean, out / "clean_shipments.csv", CLEAN_FORMATS)
    write_csv(rejects, out / "rejects.csv", {})
    write_csv(metrics, out / "delivery_metrics.csv", METRIC_FORMATS)
    write_csv(report, out / "carrier_report.csv", REPORT_FORMATS)

    summary = {
        "rows_read": len(raw),
        "clean": len(clean),
        "rejected": len(rejects),
        "rejects_by_reason": {reason: int(n) for reason, n in sorted(rejects["reason"].value_counts().items())},
        "events": event_stats,
        "customers": len(customers),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
