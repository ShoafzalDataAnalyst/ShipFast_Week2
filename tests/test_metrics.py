"""My tests for delivery_metrics (rules: TASKS.md T6)."""
import datetime as dt

import pandas as pd

from shipfast.events import delivery_metrics


def shipments(*rows):
    """rows: (shipment_id, created_at, promised_date, status)"""
    return pd.DataFrame([{"shipment_id": s, "created_at": c, "promised_date": p, "status": st}
                         for s, c, p, st in rows])


def events(*rows):
    """rows: (shipment_id, type, ts)"""
    return pd.DataFrame([{"event_id": f"E{i}", "shipment_id": s, "type": t, "ts": ts}
                         for i, (s, t, ts) in enumerate(rows)])


T = dt.datetime


def test_delivery_metrics():
    clean = shipments(
        ("SF-3", T(2026, 11, 1, 10, 0), dt.date(2026, 11, 2), "delivered"),   # late
        ("SF-1", T(2026, 11, 1, 10, 0), dt.date(2026, 11, 3), "in_transit"),  # delivered by events
        ("SF-2", T(2026, 11, 1, 10, 0), dt.date(2026, 11, 3), "cancelled"),   # cancelled: never delivered
        ("SF-4", T(2026, 11, 1, 10, 0), None, "delivered"),                   # no promised date
        ("SF-5", T(2026, 11, 1, 10, 0), dt.date(2026, 11, 3), "created"),     # no delivery
    )
    ev = events(
        ("SF-1", "delivered", T(2026, 10, 31, 9, 0)),    # before created_at: broken clock, ignored
        ("SF-1", "delivered", T(2026, 11, 3, 12, 0)),
        ("SF-1", "delivered", T(2026, 11, 2, 22, 30)),   # the earliest valid one
        ("SF-1", "picked_up", T(2026, 11, 1, 11, 0)),    # not a delivery
        ("SF-2", "delivered", T(2026, 11, 2, 10, 0)),
        ("SF-3", "delivered", T(2026, 11, 3, 10, 0)),
        ("SF-4", "delivered", T(2026, 11, 1, 10, 0)),    # exactly at created_at: counts
        ("SF-9", "delivered", T(2026, 11, 2, 10, 0)),    # unknown shipment: ignored
    )
    m = delivery_metrics(clean, ev)
    assert list(m.columns) == ["shipment_id", "delivered_at", "transit_hours", "on_time"]
    assert m["shipment_id"].tolist() == ["SF-1", "SF-2", "SF-3", "SF-4", "SF-5"]
    assert m["delivered_at"].tolist() == [T(2026, 11, 2, 22, 30), None, T(2026, 11, 3, 10, 0),
                                          T(2026, 11, 1, 10, 0), None]
    assert m["transit_hours"].tolist() == [36.5, None, 48.0, 0.0, None]
    assert m["on_time"].tolist() == [True, None, False, None, None]