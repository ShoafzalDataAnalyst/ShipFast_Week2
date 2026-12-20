"""T5–T6: tracking events and delivery metrics."""
from __future__ import annotations
from .parsing import parse_datetime

import datetime as dt
import pandas as pd
import json 
import pathlib
EVENT_FIELDS = ["event_id", "shipment_id", "type", "ts"]

def _parse_event(line: str) -> dict | None:
    """One line -> event dict, or None if it's a bad line (DATASET.md §3)."""
    try:
        obj = json.loads(line)
    except json.JSONDecodeError:                 # not valid JSON (e.g. truncated)
        return None
    if not isinstance(obj, dict):                # valid JSON, but not an object
        return None
    for field in EVENT_FIELDS:                   # missing or empty field
        value = obj.get(field)
        if value is None or str(value).strip() == "":
            return None
    try:
        ts = parse_datetime(obj["ts"])           # reuse T2: converts Z / +03:00 to Tashkent
    except ValueError:
        return None
    return {"event_id": obj["event_id"], "shipment_id": obj["shipment_id"], "type": obj["type"], "ts": ts}

def read_events(folder) -> tuple[pd.DataFrame, dict]:
    """T5. Read every *.jsonl file in folder -> (events DataFrame, stats dict)."""
    files = sorted((p for p in pathlib.Path(folder).glob("*.jsonl") if p.is_file()), key=lambda p: p.name)
    stats = {"files": len(files), "lines": 0, "bad_lines": 0, "duplicates": 0, "events": 0}
    seen = set()
    rows = []
    for path in files:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip() == "":           
                    continue
                stats["lines"] += 1
                event = _parse_event(line)
                if event is None:
                    stats["bad_lines"] += 1
                    continue
                if event["event_id"] in seen:    
                    stats["duplicates"] += 1
                    continue
                seen.add(event["event_id"])
                rows.append(event)

    events = pd.DataFrame(rows, columns=EVENT_FIELDS)
    events["ts"] = pd.to_datetime(events["ts"])
    events = events.sort_values(["ts", "event_id"]).reset_index(drop=True)
    stats["events"] = len(events)
    return events, stats

METRIC_COLUMNS = ["shipment_id", "delivered_at", "transit_hours", "on_time"]

def _as_date(value):
    """promised_date -> date or None (also accepts a datetime/Timestamp, or NaN/NaT for empty)."""
    if value is None or pd.isna(value):
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    return value


def _first_deliveries(clean: pd.DataFrame, events: pd.DataFrame) -> pd.Series:
    """shipment_id -> earliest 'delivered' ts that is not before created_at."""
    delivered = events.loc[events["type"] == "delivered", ["shipment_id", "ts"]]
    joined = clean[["shipment_id", "created_at"]].merge(delivered, on="shipment_id", how="inner")
    joined = joined[joined["ts"] >= joined["created_at"]]      # ignore broken device clocks
    return joined.groupby("shipment_id")["ts"].min()

def delivery_metrics(clean: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """T6. One row per clean shipment: shipment_id, delivered_at, transit_hours, on_time."""
    first_delivery = _first_deliveries(clean, events)

    rows = []
    for r in clean.sort_values("shipment_id").to_dict("records"):
        delivered_at = first_delivery.get(r["shipment_id"])
        if r["status"] == "cancelled":                 # cancelled: never delivered
            delivered_at = None

        if delivered_at is None:
            transit_hours = None
        else:
            delivered_at = pd.Timestamp(delivered_at).to_pydatetime()   # plain Python datetime
            transit_hours = round((delivered_at - r["created_at"]).total_seconds() / 3600, 2)

        promised = _as_date(r["promised_date"])
        if delivered_at is None or promised is None:
            on_time = None
        else:
            on_time = delivered_at.date() <= promised

        rows.append({"shipment_id": r["shipment_id"], "delivered_at": delivered_at,
                     "transit_hours": transit_hours, "on_time": on_time})
    return pd.DataFrame(rows, columns=METRIC_COLUMNS, dtype=object)   # object keeps real None
        
        

