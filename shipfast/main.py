"""T10: the pipeline.

    python -m shipfast.main --data data --out out --api-url http://localhost:8000 --api-key dev-key [--dsn ...]
"""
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
    raise NotImplementedError("T10: read, clean, read events, metrics, report, customers; write the 5 output files")


if __name__ == "__main__":
    sys.exit(main())
