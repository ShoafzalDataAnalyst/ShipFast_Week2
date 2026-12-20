"""My tests for ApiClient (rules: TASKS.md T7)."""
import datetime as dt
import threading

import pytest
import requests

from mock_api.server import make_server
from shipfast.api import ApiClient, ApiError


class FakeResponse:
    def __init__(self, status, body=None, headers=None):
        self.status_code = status
        self._body = body
        self.headers = headers or {}
        self.text = str(body)

    def json(self):
        return self._body


def fake_get(monkeypatch, answers):
    """Make requests.get return the given answers one by one; record every call."""
    calls = []

    def get(url, headers=None, params=None, timeout=None):
        calls.append({"url": url, "headers": headers, "params": params, "timeout": timeout})
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(requests, "get", get)
    return calls


def client(waits):
    return ApiClient("http://api", "k", timeout=1.5, max_retries=3, backoff=0.5, sleep=waits.append)


def test_success_sends_key_and_timeout(monkeypatch):
    calls = fake_get(monkeypatch, [FakeResponse(200, {"ok": 1})])
    assert client([]).get_json("/x", {"a": 1}) == {"ok": 1}
    assert calls == [{"url": "http://api/x", "headers": {"X-API-Key": "k"}, "params": {"a": 1}, "timeout": 1.5}]


def test_retries_with_backoff_and_retry_after(monkeypatch):
    waits = []
    fake_get(monkeypatch, [FakeResponse(503), requests.Timeout(), FakeResponse(429, headers={"Retry-After": "7"}),
                           FakeResponse(200, {"ok": 1})])
    assert client(waits).get_json("/x") == {"ok": 1}
    assert waits == [0.5, 1.0, 7.0]           # k=0, k=1, then Retry-After instead of 2.0


def test_gives_up_after_max_retries(monkeypatch):
    waits = []
    calls = fake_get(monkeypatch, [FakeResponse(500)] * 4)
    with pytest.raises(ApiError) as e:
        client(waits).get_json("/x")
    assert e.value.status == 500
    assert len(calls) == 4 and waits == [0.5, 1.0, 2.0]


def test_status_none_after_connection_errors(monkeypatch):
    fake_get(monkeypatch, [requests.ConnectionError()] * 4)
    with pytest.raises(ApiError) as e:
        client([]).get_json("/x")
    assert e.value.status is None


@pytest.mark.parametrize("status", [400, 401, 404])
def test_other_status_fails_at_once(monkeypatch, status):
    waits = []
    calls = fake_get(monkeypatch, [FakeResponse(status)])
    with pytest.raises(ApiError) as e:
        client(waits).get_json("/x")
    assert e.value.status == status
    assert len(calls) == 1 and waits == []


def test_rates_fallback_and_cache(monkeypatch):
    calls = fake_get(monkeypatch, [FakeResponse(404), FakeResponse(404), FakeResponse(200, {"rates": {"UZS": 12800.0}})])
    c = client([])
    assert c.get_rate(dt.date(2026, 11, 9), "UZS") == 12800.0
    assert [call["params"]["date"] for call in calls] == ["2026-11-09", "2026-11-08", "2026-11-07"]
    assert c.get_rate(dt.date(2026, 11, 9), " uzs ") == 12800.0     # cached: no new request
    assert c.get_rate(dt.date(2026, 11, 9), "USD") == 1.0           # USD: no request
    assert len(calls) == 3


def test_rates_give_up_after_7_days(monkeypatch):
    calls = fake_get(monkeypatch, [FakeResponse(404)] * 8)
    with pytest.raises(ApiError):
        client([]).get_rates(dt.date(2026, 11, 9))
    assert len(calls) == 8                     # the day itself + 7 days back


@pytest.fixture
def server():
    """The real mock API, on a free port, with its random failures switched on."""
    srv = make_server(port=0, key="dev-key", slow_seconds=1.0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_against_mock_server(server):
    c = ApiClient(server, "dev-key", timeout=0.3, sleep=lambda s: None)
    assert len(c.get_all_customers()) == 2500
    assert c.get_rate(dt.date(2026, 11, 8), "UZS") == c.get_rate(dt.date(2026, 11, 7), "UZS")   # Sunday -> Saturday
    with pytest.raises(ApiError) as e:
        ApiClient(server, "wrong-key", sleep=lambda s: None).get_json("/rates", {"date": "2026-11-03"})
    assert e.value.status == 401