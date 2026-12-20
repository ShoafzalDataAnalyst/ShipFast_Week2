"""T1–T3: parsing helpers. Rules: TASKS.md and DATASET.md."""
from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal

#step 1
_EMPTY = {"", "-", "n/a", "na", "null", "none"}
_TOKENS = re.compile(r"so'm|som|uzs|usd|kzt", re.IGNORECASE)
_CENT = Decimal("0.01")

    
def _two_places(d: Decimal) -> Decimal:
    """Decimal -> exactly 2 places; ValueError if it has more than 2 or is NaN/Infinity."""
    #step 2
    if not d.is_finite():
        raise ValueError(f"not a finite number: {d}")
    if d.as_tuple().exponent < -2:
        raise ValueError(f"more than 2 decimals: {d}")
    return d.quantize(_CENT)


def parse_amount(value) -> Decimal | None:
    """T1. A money string (or int/Decimal) -> Decimal with exactly 2 decimals, None if empty, ValueError if invalid."""
    # Step 3
    if value is None:
        return None
    if isinstance(value, bool):                    # must come before int (bool is an int)
        raise ValueError(f"not an amount: {value!r}")
    if isinstance(value, int):
        return Decimal(value).quantize(_CENT)
    if isinstance(value, Decimal):
        return _two_places(value)
    if not isinstance(value, str):                
        raise ValueError(f"not an amount: {value!r}")

    # Step 4: 
    if value.strip().lower() in _EMPTY:
        return None
    s = re.sub(r"\s", "", value)                   # all whitespace
    s = s.replace("$", "")
    s = _TOKENS.sub("", s)                         # so'm, som, UZS, USD, KZT

    # Step 5
    negative = s.startswith("-")
    if negative:
        s = s[1:]
    if not re.fullmatch(r"[0-9.,]+", s):
        raise ValueError(f"not an amount: {value!r}")

    # Step 6
    if "." in s and "," in s:                      
        dec = "." if s.rfind(".") > s.rfind(",") else ","
        thou = "," if dec == "." else "."
    elif "." in s or "," in s:                     # only one kind
        sep = "." if "." in s else ","
        tail = s.split(sep)[-1]                    # digits after the last separator
        if s.count(sep) == 1 and len(tail) in (1, 2):
            dec, thou = sep, None                  # 12,50  12,5
        elif s.count(sep) > 1 or len(tail) == 3:
            dec, thou = None, sep                  # 125,000  1.250.000
        else:
            raise ValueError(f"not an amount: {value!r}")
    else:                                          # no separator at all
        dec, thou = None, None

    # Step 7
    if dec:
        int_part, frac = s.rsplit(dec, 1)
    else:
        int_part, frac = s, "0"
    if not re.fullmatch(r"[0-9]{1,2}", frac):      # more than 2 decimals -> error
        raise ValueError(f"bad decimals: {value!r}")
    if thou and thou in int_part:                  
        if not re.fullmatch(r"[0-9]{1,3}(" + re.escape(thou) + r"[0-9]{3})*", int_part):
            raise ValueError(f"bad thousands grouping: {value!r}")
        int_part = int_part.replace(thou, "")
    elif not re.fullmatch(r"[0-9]+", int_part):
        raise ValueError(f"not an amount: {value!r}")
    result = Decimal(int_part + "." + frac).quantize(_CENT)
    return -result if negative else result

def parse_datetime(value) -> dt.datetime | None:
    """T2. Any supported timestamp -> NAIVE datetime in Tashkent local time (UTC+5). None if empty."""
    raise NotImplementedError


def parse_date(value) -> dt.date | None:
    """T2. YYYY-MM-DD, DD.MM.YYYY or MM/DD/YYYY -> date. None if empty."""
    raise NotImplementedError


def parse_weight(value) -> float | None:
    """T3. '1.5', '1,5', '2.25 kg', '1500g' -> kilograms rounded to 3 decimals. None if empty."""
    raise NotImplementedError


def normalize_phone(value) -> str | None:
    """T3. Any Uzbek phone spelling -> '+998XXXXXXXXX', or None if it isn't a valid Uzbek number."""
    raise NotImplementedError
