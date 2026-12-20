"""My own tests for parsing.py (rules: DATASET.md §5)."""
import datetime as dt
from decimal import Decimal

import pytest

from shipfast.parsing import normalize_phone, parse_amount, parse_date, parse_datetime, parse_weight


# ---------- T1: parse_amount ----------

@pytest.mark.parametrize("raw, expected", [
    ("125 000", "125000.00"),
    ("1,250.50", "1250.50"),
    ("1.250,50", "1250.50"),
    ("$12.50", "12.50"),
    ("98 000 so'm", "98000.00"),
    ("12,50", "12.50"),
    ("12,5", "12.50"),
    ("125,000", "125000.00"),
    ("1.250.000", "1250000.00"),
    ("-1,250.50", "-1250.50"),
    ("1\u00a0250", "1250.00"),
])
def test_amount_valid(raw, expected):
    assert parse_amount(raw) == Decimal(expected)


@pytest.mark.parametrize("raw", [None, "", "   ", "-", "N/A", "na", "NULL", "None"])
def test_amount_empty(raw):
    assert parse_amount(raw) is None


@pytest.mark.parametrize("raw", ["abc", "1,250.505", "1234,567", "12,34,567", "$", "12."])
def test_amount_invalid(raw):
    with pytest.raises(ValueError):
        parse_amount(raw)


def test_amount_non_string():
    assert parse_amount(5) == Decimal("5.00")
    assert parse_amount(Decimal("12.5")) == Decimal("12.50")


# ---------- T2: parse_datetime / parse_date ----------

@pytest.mark.parametrize("raw, expected", [
    ("2026-11-03 14:22:05", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("2026-11-03 14:22", dt.datetime(2026, 11, 3, 14, 22)),
    ("2026-11-03T14:22:05", dt.datetime(2026, 11, 3, 14, 22, 5)),
    ("03.11.2026 14:22", dt.datetime(2026, 11, 3, 14, 22)),
    ("11/03/2026 14:22", dt.datetime(2026, 11, 3, 14, 22)),              # MM/DD (US)
    ("2026-11-03T09:22:05Z", dt.datetime(2026, 11, 3, 14, 22, 5)),       # UTC +5
    ("2026-11-03T09:22:05+03:00", dt.datetime(2026, 11, 3, 11, 22, 5)),  # Moscow +2
    ("2026-11-03T09:22:05+05:00", dt.datetime(2026, 11, 3, 9, 22, 5)),   # already Tashkent
    ("1795879181", dt.datetime(2026, 11, 28, 20, 19, 41)),               # epoch
    ("  2026-11-03 14:22  ", dt.datetime(2026, 11, 3, 14, 22)),          # spaces
])
def test_datetime_valid(raw, expected):
    assert parse_datetime(raw) == expected


@pytest.mark.parametrize("raw", ["31.11.2026 10:00", "2026-11-03", "yesterday", "12345678", "13/01/2026 10:00"])
def test_datetime_invalid(raw):
    with pytest.raises(ValueError):
        parse_datetime(raw)


def test_datetime_empty():
    assert parse_datetime(None) is None
    assert parse_datetime("  ") is None


@pytest.mark.parametrize("raw", ["2026-11-05", "05.11.2026", "11/05/2026"])
def test_date_valid(raw):
    assert parse_date(raw) == dt.date(2026, 11, 5)


@pytest.mark.parametrize("raw", ["soon", "2026-11-05 10:00", "31.11.2026"])
def test_date_invalid(raw):
    with pytest.raises(ValueError):
        parse_date(raw)


def test_date_empty():
    assert parse_date("") is None
    assert parse_date(None) is None
    
# ---------- T3: parse_weight / normalize_phone ----------

@pytest.mark.parametrize("raw, expected", [
    ("1.5", 1.5), ("1,5", 1.5), ("2.25 kg", 2.25), ("1500g", 1.5), ("0.7KG", 0.7),
    ("11361g", 11.361), ("5", 5.0), ("-2", -2.0), (" 2 kg ", 2.0), ("1234g", 1.234),
])
def test_weight_valid(raw, expected):
    assert parse_weight(raw) == expected


@pytest.mark.parametrize("raw", ["heavy", "1.5 lb", "kg", "1,500.5", "1.", "1.5kgs"])
def test_weight_invalid(raw):
    with pytest.raises(ValueError):
        parse_weight(raw)


def test_weight_empty():
    assert parse_weight("") is None
    assert parse_weight(None) is None


@pytest.mark.parametrize("raw, expected", [
    ("+998 90 123 45 67", "+998901234567"),   # 12 digits starting with 998
    ("998904086339", "+998904086339"),
    ("90-123-45-67", "+998901234567"),        # 9 digits
    ("(93) 883 1834", "+998938831834"),
    ("8 90 123-45-67", "+998901234567"),      # old format: 10 digits starting with 8
    ("n/a", None), ("", None), (None, None),
    ("12345", None),                          # too short
    ("+7 701 123 45 67", None),               # 11 digits: not Uzbek
])
def test_phone(raw, expected):
    assert normalize_phone(raw) == expected
