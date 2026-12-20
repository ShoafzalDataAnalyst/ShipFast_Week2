'''
### Money (`cost`)
- **Empty:** `None`, `""`, whitespace, `-`, `n/a`, `na`, `null`, `none` (case-insensitive) mean
  "no value": return `None`.
- **Removed before parsing:** whitespace (including the non-breaking spaces U+00A0, U+202F and
  U+2009), `$`, and the tokens `so'm`, `som`, `UZS`, `USD`, `KZT` (case-insensitive).
- **Sign:** a leading `-` makes the amount negative.
- **Separators:**
  - Both `.` and `,` present: the one that comes **last** is the decimal separator, and the other
    is the thousands separator.
  - Only one kind, **once**, followed by **1–2 digits**: decimal separator (`12,50`, `12,5`).
  - Only one kind, followed by exactly 3 digits, or appearing **more than once**: thousands
    separator (`125,000`, `1.250.000`).
- **Thousands grouping:** the first group has 1–3 digits and every later group exactly 3.
- **The result** is a `Decimal` with exactly 2 decimal places. Anything else, including more than
  2 decimals, raises `ValueError`.
- **Non-string inputs:** `int` and `Decimal` are accepted.
'''

from decimal import Decimal

import pytest

from shipfast.parsing import parse_amount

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