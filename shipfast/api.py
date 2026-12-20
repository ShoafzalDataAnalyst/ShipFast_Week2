"""T7: client for the ShipFast partner API (mock_api/server.py)."""
from __future__ import annotations

import datetime as dt
import time

import requests


class ApiError(Exception):
    """Raised for API failures. `status` is the HTTP status code, or None for a timeout/connection error."""

    def __init__(self, status, message=""):
        super().__init__(f"API error {status}: {message}")
        self.status = status

RETRY_STATUSES = {429, 500, 502, 503, 504}


def _retry_after(response):
    """The Retry-After header in seconds, or None if it's missing or not a number."""
    value = response.headers.get("Retry-After")
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None

class ApiClient:
    def __init__(self, base_url, api_key, timeout=2.0, max_retries=4, backoff=0.5, sleep=time.sleep):
        """Keep every argument. Always wait with self.sleep (never time.sleep directly): tests replace it."""
        self.base_url = base_url.rstrip("/")     # "http://x/" -> "http://x", so base_url + "/rates" works
        self.api_key = api_key
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff = backoff
        self.sleep = sleep
        self._rates_cache = {}                   # day -> rates dict

    def get_json(self, path, params=None):
        """GET base_url + path with retries. Returns the parsed JSON body."""
        url = self.base_url + path
        status = None
        for attempt in range(self.max_retries + 1):          # 1 try + max_retries retries
            wait = self.backoff * 2 ** attempt
            try:
                response = requests.get(url, headers={"X-API-Key": self.api_key},
                                        params=params, timeout=self.timeout)
            except (requests.Timeout, requests.ConnectionError):
                status = None                                # no HTTP status for these
            else:
                status = response.status_code
                if status == 200:
                    return response.json()
                if status not in RETRY_STATUSES:             # 401, 404, ...: fail at once
                    raise ApiError(status, response.text[:200])
                retry_after = _retry_after(response)
                if retry_after is not None:
                    wait = retry_after                       # the server says how long
            if attempt < self.max_retries:                   # no wait after the last attempt
                self.sleep(wait)
        raise ApiError(status, f"{path}: gave up after {self.max_retries} retries")

    def get_rates(self, day: dt.date) -> dict:
        """Rates for `day` (or the closest earlier day that has rates, at most 7 days back). Cached."""
        if isinstance(day, dt.datetime):        # accept a datetime too
            day = day.date()
        if day in self._rates_cache:
            return self._rates_cache[day]
        for days_back in range(8):              # the day itself, then up to 7 days back
            d = day - dt.timedelta(days=days_back)
            if d in self._rates_cache:
                rates = self._rates_cache[d]
                break
            try:
                rates = self.get_json("/rates", {"date": d.isoformat()})["rates"]
            except ApiError as e:
                if e.status == 404:             # no rates that day -> try the day before
                    continue
                raise                           # any other error: let it go up
            self._rates_cache[d] = rates
            break
        else:
            raise ApiError(404, f"no rates for {day} or the 7 days before")
        self._rates_cache[day] = rates
        return rates

    def get_rate(self, day: dt.date, currency: str) -> float:
        """Units of `currency` per 1 USD on `day`. USD is always 1.0 (no request)."""
        currency = currency.strip().upper()
        if currency == "USD":
            return 1.0                          # no request
        return float(self.get_rates(day)[currency])

    def get_all_customers(self) -> list:
        """Every customer, following next_page until it is null."""
        customers = []
        page = 1
        while page is not None:
            data = self.get_json("/customers", {"page": page})
            customers.extend(data["items"])     # extend = add every item of the list
            page = data["next_page"]
        return customers
