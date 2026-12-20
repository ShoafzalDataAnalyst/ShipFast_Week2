"""T4: shipment cleaning."""
from __future__ import annotations

import json
import pathlib

import pandas as pd

from .parsing import normalize_phone, parse_amount, parse_date, parse_datetime, parse_weight  # noqa: F401

CLEAN_COLUMNS = ["shipment_id", "customer_phone", "carrier_code", "origin_city", "dest_city", "created_at",
                 "promised_date", "weight_kg", "cost", "currency", "status", "updated_at"]
_VALID_STATUSES = {"created", "in_transit", "delivered", "cancelled", "lost"}


def _normalize_status(value: str) -> str:
    """Trim, lower-case, '-' and spaces -> '_', 'canceled' -> 'cancelled'."""
    s = value.strip().lower().replace("-", "_").replace(" ", "_")
    return "cancelled" if s == "canceled" else s


def _city_lookup(cities: dict) -> dict:
    """{'toshkent': 'Tashkent', 'tashkent': 'Tashkent', ...}: every alias AND the canonical name."""
    lookup = {}
    for canonical, aliases in cities.items():
        for name in [canonical, *aliases]:          # *aliases = unpack the list into this one
            lookup[name.strip().casefold()] = canonical
    return lookup

def _check_row(r: dict, carrier_codes: set, city_lookup: dict):
    """Return (reason, None) for the first rule that fails, or (None, clean_row_dict)."""
    # 1. BAD_DATE
    try:
        created_at = parse_datetime(r["created_at"])
        promised_date = parse_date(r["promised_date"])      # empty -> None, which is fine
    except ValueError:
        return "BAD_DATE", None
    if created_at is None:                                  # created_at must not be empty
        return "BAD_DATE", None

    # 2. BAD_WEIGHT
    try:
        weight = parse_weight(r["weight_kg"])
    except ValueError:
        weight = None
    if weight is None or weight <= 0:
        return "BAD_WEIGHT", None

    # 3. BAD_COST
    try:
        cost = parse_amount(r["cost"])
    except ValueError:
        cost = None
    if cost is None or cost <= 0:
        return "BAD_COST", None

    # 4. UNKNOWN_CARRIER
    carrier = r["carrier_code"].strip().upper()
    if carrier not in carrier_codes:
        return "UNKNOWN_CARRIER", None

    # 5. UNKNOWN_CITY
    origin = city_lookup.get(r["origin_city"].strip().casefold())
    dest = city_lookup.get(r["dest_city"].strip().casefold())
    if origin is None or dest is None:
        return "UNKNOWN_CITY", None

    # 6. BAD_STATUS
    status = _normalize_status(r["status"])
    if status not in _VALID_STATUSES:
        return "BAD_STATUS", None

    return None, {
        "shipment_id": r["shipment_id"],
        "customer_phone": normalize_phone(r["customer_phone"]),
        "carrier_code": carrier,
        "origin_city": origin,
        "dest_city": dest,
        "created_at": created_at,
        "promised_date": promised_date,
        "weight_kg": weight,
        "cost": cost,
        "currency": r["currency"].strip().upper(),
        "status": status,
        "updated_at": parse_datetime(r["updated_at"]),
    }

def load_reference(data_dir) -> tuple[list[dict], dict]:
    """Given: returns (carriers, cities) from carriers.json and cities.json."""
    d = pathlib.Path(data_dir)
    carriers = json.loads((d / "carriers.json").read_text(encoding="utf-8"))["carriers"]
    cities = json.loads((d / "cities.json").read_text(encoding="utf-8"))
    return carriers, cities


def read_shipments(path) -> pd.DataFrame:
    """Given: every column as a string, empty cells as "" (not NaN)."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def clean_shipments(raw: pd.DataFrame, carriers: list[dict], cities: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """T4. Returns (clean, rejects). See TASKS.md for the exact rules, columns and order."""
    df = raw.copy()                                   # never change the caller's DataFrame
    df["row"] = range(1, len(df) + 1)                 # row number n = n-th data row
    df["shipment_id"] = df["shipment_id"].str.strip()

    # Step 1: missing id
    rejects = [{"row": n, "shipment_id": "", "reason": "MISSING_ID"}
               for n in df.loc[df["shipment_id"] == "", "row"]]
    df = df[df["shipment_id"] != ""].copy()

    # Step 2: keep the latest version (ties: the later row wins)
    df["_updated"] = df["updated_at"].map(parse_datetime)
    df = df.sort_values(["shipment_id", "_updated", "row"]).drop_duplicates("shipment_id", keep="last")

    # Step 3: validate the kept rows
    carrier_codes = {c["code"].strip().upper() for c in carriers}
    city_lookup = _city_lookup(cities)
    clean_rows = []
    for r in df.to_dict("records"):
        reason, clean_row = _check_row(r, carrier_codes, city_lookup)
        if reason:
            rejects.append({"row": r["row"], "shipment_id": r["shipment_id"], "reason": reason})
        else:
            clean_rows.append(clean_row)

    # Build the two results
    clean = pd.DataFrame(clean_rows, columns=CLEAN_COLUMNS, dtype=object)   # object keeps None/Decimal/date
    clean["created_at"] = pd.to_datetime(clean["created_at"])
    clean["updated_at"] = pd.to_datetime(clean["updated_at"])
    clean["weight_kg"] = clean["weight_kg"].astype(float)
    clean = clean.sort_values("shipment_id").reset_index(drop=True)

    rejects = pd.DataFrame(rejects, columns=["row", "shipment_id", "reason"])
    rejects["row"] = rejects["row"].astype(int)
    rejects = rejects.sort_values("row").reset_index(drop=True)
    return clean, rejects    
