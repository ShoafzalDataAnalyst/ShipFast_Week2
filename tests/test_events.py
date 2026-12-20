"""My tests for read_events (rules: DATASET.md §3, TASKS.md T5)."""
import datetime as dt

from shipfast.events import read_events

GOOD = '{"event_id": "%s", "shipment_id": "SF-1", "type": "delivered", "ts": "%s"}'


def write(folder, name, lines):
    (folder / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_read_events(tmp_path):
    write(tmp_path, "2026-11-02.jsonl", [
        GOOD % ("E2", "2026-11-02T10:00:00+03:00"),     # Moscow -> 12:00 Tashkent
        GOOD % ("E1", "2026-11-01T10:00:00Z"),          # duplicate of E1 from the earlier file
    ])
    write(tmp_path, "2026-11-01.jsonl", [
        GOOD % ("E1", "2026-11-01T05:00:00Z"),          # UTC -> 10:00 Tashkent
        "",                                             # blank: skipped, not counted
        "   ",                                          # blank too
        '{"event_id": "E3", "shipment_id": "SF-1", "ty',  # truncated JSON
        '["not", "an", "object"]',                      # not an object
        'null',                                         # not an object
        '{"event_id": "E4", "shipment_id": "SF-1", "type": "delivered"}',              # missing ts
        '{"event_id": "", "shipment_id": "SF-1", "type": "delivered", "ts": "2026-11-01T05:00:00Z"}',  # empty
        GOOD % ("E5", "yesterday"),                     # ts can't be parsed
    ])
    write(tmp_path, "notes.txt", [GOOD % ("E9", "2026-11-01T05:00:00Z")])   # not .jsonl: ignored

    events, stats = read_events(tmp_path)

    assert stats == {"files": 2, "lines": 9, "bad_lines": 6, "duplicates": 1, "events": 2}
    assert list(events.columns) == ["event_id", "shipment_id", "type", "ts"]
    assert events["event_id"].tolist() == ["E1", "E2"]          # sorted by ts
    assert events["ts"].tolist() == [dt.datetime(2026, 11, 1, 10, 0), dt.datetime(2026, 11, 2, 12, 0)]


def test_sort_ties_by_event_id(tmp_path):
    write(tmp_path, "a.jsonl", [GOOD % ("E7", "2026-11-01T05:00:00Z"), GOOD % ("E6", "2026-11-01T10:00:00+05:00")])
    events, _ = read_events(tmp_path)
    assert events["event_id"].tolist() == ["E6", "E7"]