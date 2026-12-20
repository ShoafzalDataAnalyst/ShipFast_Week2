"""My tests for carrier_report (rules: TASKS.md T8)."""
import datetime as dt
from decimal import Decimal

import pandas as pd

from shipfast.report import carrier_report

CARRIERS = [{"code": "SWF", "name": "Swift Cargo"}, {"code": "BRQ", "name": "Barq Delivery"},
            {"code": "ORZ", "name": "Orzu Express"}]
RATES = {"UZS": 12500.0, "KZT": 500.0}


def get_rate(day, currency):
    assert isinstance(day, dt.date)
    return 1.0 if currency == "USD" else RATES[currency]


def test_carrier_report():
    T = dt.datetime
    clean = pd.DataFrame([
        {"shipment_id": "S1", "carrier_code": "SWF", "status": "delivered", "created_at": T(2026, 11, 3, 9), "cost": Decimal("125000.00"), "currency": "UZS"},
        {"shipment_id": "S2", "carrier_code": "SWF", "status": "delivered", "created_at": T(2026, 11, 3, 9), "cost": Decimal("12.50"), "currency": "USD"},
        {"shipment_id": "S3", "carrier_code": "SWF", "status": "in_transit", "created_at": T(2026, 11, 3, 9), "cost": Decimal("1000.00"), "currency": "KZT"},
        {"shipment_id": "S4", "carrier_code": "SWF", "status": "cancelled", "created_at": T(2026, 11, 3, 9), "cost": Decimal("999.00"), "currency": "USD"},
        {"shipment_id": "S5", "carrier_code": "ORZ", "status": "created", "created_at": T(2026, 11, 3, 9), "cost": Decimal("5.00"), "currency": "USD"},
    ])
    metrics = pd.DataFrame([
        {"shipment_id": "S1", "delivered_at": T(2026, 11, 4, 9), "transit_hours": 24.0, "on_time": True},
        {"shipment_id": "S2", "delivered_at": T(2026, 11, 5, 21), "transit_hours": 60.0, "on_time": False},
        {"shipment_id": "S3", "delivered_at": T(2026, 11, 4, 9), "transit_hours": 24.0, "on_time": True},
        {"shipment_id": "S4", "delivered_at": None, "transit_hours": None, "on_time": None},
        {"shipment_id": "S5", "delivered_at": None, "transit_hours": None, "on_time": None},
    ], dtype=object)

    report = carrier_report(clean, metrics, CARRIERS, get_rate)

    assert list(report.columns) == ["carrier_code", "carrier_name", "shipments", "delivered", "on_time_rate",
                                    "avg_transit_hours", "revenue_usd"]
    assert report.to_dict("records") == [
        # BRQ: no shipments at all, still listed
        {"carrier_code": "BRQ", "carrier_name": "Barq Delivery", "shipments": 0, "delivered": 0,
         "on_time_rate": None, "avg_transit_hours": None, "revenue_usd": 0.0},
        # ORZ: one shipment, not delivered, no on_time
        {"carrier_code": "ORZ", "carrier_name": "Orzu Express", "shipments": 1, "delivered": 0,
         "on_time_rate": None, "avg_transit_hours": None, "revenue_usd": 5.0},
        # SWF: S4 is cancelled -> left out of everything
        #   on time: 2 of 3 -> 0.6667;  hours: (24 + 60 + 24) / 3 = 36.0
        #   revenue: 125000/12500 + 12.50 + 1000/500 = 10 + 12.5 + 2 = 24.5
        {"carrier_code": "SWF", "carrier_name": "Swift Cargo", "shipments": 3, "delivered": 3,
         "on_time_rate": 0.6667, "avg_transit_hours": 36.0, "revenue_usd": 24.5},
    ]