"""My tests for load_shipments (rules: TASKS.md T9). Needs: docker compose up -d"""
import datetime as dt
import os
from decimal import Decimal

import pandas as pd
import psycopg
import pytest

from shipfast.load import load_shipments

DSN = os.environ.get("SHIPFAST_DSN", "postgresql://shipfast:shipfast@localhost:5433/shipfast")


def db_or_skip():
    try:
        return psycopg.connect(DSN, connect_timeout=2)
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL is not running (docker compose up -d)")


def shipment(sid, status, updated_at):
    return {"shipment_id": sid, "customer_phone": None, "carrier_code": "SWF", "origin_city": "Tashkent",
            "dest_city": "Bukhara", "created_at": dt.datetime(2026, 11, 1, 10, 0), "promised_date": None,
            "weight_kg": 1.5, "cost": Decimal("125000.00"), "currency": "UZS", "status": status,
            "updated_at": updated_at}


def rows(conn):
    return conn.execute("SELECT shipment_id, status FROM shipfast.shipments "
                        "WHERE shipment_id LIKE 'TEST-%' ORDER BY shipment_id").fetchall()


def test_upsert_is_idempotent_and_newer_wins():
    conn = db_or_skip()
    with conn:
        load_shipments(pd.DataFrame([shipment("TEST-1", "created", dt.datetime(2026, 11, 1, 12))]), DSN)  # creates the table
        conn.execute("DELETE FROM shipfast.shipments WHERE shipment_id LIKE 'TEST-%'")
        conn.commit()

        first = pd.DataFrame([shipment("TEST-1", "created", dt.datetime(2026, 11, 1, 12)),
                              shipment("TEST-2", "created", dt.datetime(2026, 11, 1, 12))])
        load_shipments(first, DSN)
        load_shipments(first, DSN)                                   # twice: no duplicates
        assert rows(conn) == [("TEST-1", "created"), ("TEST-2", "created")]

        newer = pd.DataFrame([shipment("TEST-1", "delivered", dt.datetime(2026, 11, 2, 12))])
        older = pd.DataFrame([shipment("TEST-2", "lost", dt.datetime(2026, 10, 30, 12))])
        load_shipments(newer, DSN)                                   # newer: updates
        load_shipments(older, DSN)                                   # older: ignored
        assert rows(conn) == [("TEST-1", "delivered"), ("TEST-2", "created")]

        conn.execute("DELETE FROM shipfast.shipments WHERE shipment_id LIKE 'TEST-%'")   # clean up
        conn.commit()