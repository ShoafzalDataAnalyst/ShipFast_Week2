"""My tests for the pipeline output format (rules: TASKS.md T10)."""
import datetime as dt
from decimal import Decimal

from shipfast.main import _fmt


def test_fmt():
    assert _fmt(None) == ""
    assert _fmt(float("nan"), ".2f") == ""
    assert _fmt(dt.datetime(2026, 11, 3, 14, 22), "datetime") == "2026-11-03 14:22:00"
    assert _fmt(dt.date(2026, 11, 5), "date") == "2026-11-05"
    assert _fmt(1.5, ".3f") == "1.500"
    assert _fmt(Decimal("9843.86"), ".2f") == "9843.86"
    assert _fmt(0.66666, ".4f") == "0.6667"
    assert _fmt(True, "bool") == "true"
    assert _fmt(False, "bool") == "false"
    assert _fmt("SF-1") == "SF-1"