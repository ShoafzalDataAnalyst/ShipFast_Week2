"""My tests for clean_shipments (rules: TASKS.md T4)."""
import datetime as dt
from decimal import Decimal

import pandas as pd
import pytest

from shipfast.cleaning import clean_shipments

CARRIERS = [{"code": "SWF", "name": "Swift Cargo"}, {"code": "ORZ", "name": "Orzu Express"}]
CITIES = {"Tashkent": ["toshkent", "ташкент"], "Bukhara": ["buxoro"]}
COLUMNS = ["shipment_id", "customer_phone", "carrier_code", "origin_city", "dest_city", "created_at",
           "promised_date", "weight_kg", "cost", "currency", "status", "updated_at"]


def row(**changes):
    """One valid raw row; pass keyword arguments to change some fields."""
    r = {"shipment_id": " SF-1 ", "customer_phone": "90-123-45-67", "carrier_code": " swf ",
         "origin_city": " ТАШКЕНТ ", "dest_city": "buxoro", "created_at": "03.11.2026 14:22",
         "promised_date": "2026-11-05", "weight_kg": "1500g", "cost": "125 000", "currency": " uzs ",
         "status": " In Transit ", "updated_at": "2026-11-03 15:00:00"}
    r.update(changes)
    return r


def make(*rows):
    return pd.DataFrame(list(rows), columns=COLUMNS)


def test_valid_row_is_cleaned():
    clean, rejects = clean_shipments(make(row()), CARRIERS, CITIES)
    assert len(rejects) == 0
    c = clean.iloc[0]
    assert c["shipment_id"] == "SF-1"
    assert c["customer_phone"] == "+998901234567"
    assert c["carrier_code"] == "SWF"
    assert (c["origin_city"], c["dest_city"]) == ("Tashkent", "Bukhara")
    assert c["created_at"] == dt.datetime(2026, 11, 3, 14, 22)
    assert c["promised_date"] == dt.date(2026, 11, 5)
    assert c["weight_kg"] == 1.5
    assert c["cost"] == Decimal("125000.00")
    assert c["currency"] == "UZS"
    assert c["status"] == "in_transit"
    assert list(clean.columns) == COLUMNS


def test_missing_id():
    clean, rejects = clean_shipments(make(row(), row(shipment_id="   ")), CARRIERS, CITIES)
    assert rejects.to_dict("records") == [{"row": 2, "shipment_id": "", "reason": "MISSING_ID"}]


def test_latest_version_wins():
    raw = make(row(status="delivered", updated_at="2026-11-04 10:00:00"),
               row(status="created", updated_at="2026-11-03 10:00:00"))
    clean, _ = clean_shipments(raw, CARRIERS, CITIES)
    assert clean["status"].tolist() == ["delivered"]


def test_same_updated_at_later_row_wins():
    raw = make(row(status="created"), row(status="lost"))
    clean, _ = clean_shipments(raw, CARRIERS, CITIES)
    assert clean["status"].tolist() == ["lost"]


def test_invalid_latest_version_rejects_shipment():
    raw = make(row(updated_at="2026-11-03 10:00:00"), row(cost="n/a", updated_at="2026-11-04 10:00:00"))
    clean, rejects = clean_shipments(raw, CARRIERS, CITIES)
    assert len(clean) == 0
    assert rejects.to_dict("records") == [{"row": 2, "shipment_id": "SF-1", "reason": "BAD_COST"}]


@pytest.mark.parametrize("changes, reason", [
    ({"created_at": ""}, "BAD_DATE"),
    ({"created_at": "yesterday"}, "BAD_DATE"),
    ({"promised_date": "soon"}, "BAD_DATE"),
    ({"weight_kg": "-2"}, "BAD_WEIGHT"),
    ({"weight_kg": "heavy"}, "BAD_WEIGHT"),
    ({"cost": "0"}, "BAD_COST"),
    ({"carrier_code": "XXX"}, "UNKNOWN_CARRIER"),
    ({"dest_city": "Paris"}, "UNKNOWN_CITY"),
    ({"status": "returned"}, "BAD_STATUS"),
    ({"weight_kg": "", "cost": "", "status": "???"}, "BAD_WEIGHT"),   # first reason in the order wins
])
def test_reject_reasons(changes, reason):
    clean, rejects = clean_shipments(make(row(**changes)), CARRIERS, CITIES)
    assert len(clean) == 0
    assert rejects["reason"].tolist() == [reason]


def test_empty_values_are_none():
    clean, _ = clean_shipments(make(row(customer_phone="n/a", promised_date="", status="Canceled")),
                               CARRIERS, CITIES)
    assert clean["customer_phone"][0] is None
    assert clean["promised_date"][0] is None
    assert clean["status"][0] == "cancelled"