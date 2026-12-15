"""Bounded public OKX GETs and raw discovery evidence."""

import hashlib
import json
import re
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import requests

from .guard import assert_before_holdout, timestamp_ms

BASE = "https://www.okx.com"
CANDLES = "/api/v5/market/history-candles"
FUNDING = "/api/v5/public/funding-rate-history"
INSTRUMENTS = "/api/v5/public/instruments"
CATALOG = "/api/v5/public/market-data-history"
CDN = "https://static.okx.com/cdn/okex/traderecords"
# Seconds between starts, including retries, below half the published limits.
INTERVAL = {CANDLES: 0.23, FUNDING: 0.45, INSTRUMENTS: 0.23, CATALOG: 1.0, "archive": 1.0}


def midnight(day: date) -> int:
    return timestamp_ms(datetime.combine(day, datetime.min.time(), UTC))


def period_bounds(day: date, monthly: bool) -> tuple[int, int]:
    if monthly:
        if day.day != 1:
            raise ValueError("monthly archive dates must be the first of the month")
        end = (day + timedelta(days=32)).replace(day=1)
    else:
        end = day + timedelta(days=1)
    start_ms, end_ms = midnight(day), midnight(end) - 1
    assert_before_holdout(end_ms)
    return start_ms, end_ms


def archive_url(kind: str, inst: str, day: date) -> str:
    period_bounds(day, monthly=kind == "funding")
    if not re.fullmatch(r"[A-Z0-9]+-USDT(?:-SWAP)?", inst):
        raise ValueError("invalid archive instrument")
    if kind == "funding" and inst.endswith("-SWAP"):
        return f"{CDN}/swaprates/monthly/{day:%Y%m}/{inst}-fundingrates-{day:%Y-%m}.zip"
    if kind == "trades":
        return f"{CDN}/trades/daily/{day:%Y%m%d}/{inst}-trades-{day:%Y-%m-%d}.zip"
    raise ValueError("unsupported archive type")


class DiscoveryError(RuntimeError):
    pass


class Discovery:
    def __init__(self, output: Path, session=None):
        self.output = output
        self.output.mkdir(parents=True, exist_ok=True)
        self.session = session if session is not None else requests.Session()
        if session is None:
            self.session.trust_env = False
        self.last_start = {}
        self.attempts = []
        self.samples = set()

    def _get(self, endpoint, url, params=None, filename=None, upper=None, validate=None):
        for attempt in range(3):
            wait = self.last_start.get(endpoint, 0) + INTERVAL[endpoint] - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            started = time.monotonic()
            self.last_start[endpoint] = started
            entry = {"endpoint": endpoint, "url": url, "params": params, "start": started}
            if upper is not None:
                entry["latest_possible_ms"] = upper
            self.attempts.append(entry)
            try:
                response = self.session.get(url, params=params, timeout=(8, 25), allow_redirects=False)
            except requests.RequestException as exc:
                entry["error"] = str(exc)
                if attempt == 2:
                    raise DiscoveryError(str(exc)) from exc
                time.sleep(2**attempt)
                continue
            entry["seconds"] = time.monotonic() - started
            entry["status"] = response.status_code
            try:
                payload = response.json() if endpoint != "archive" else None
            except ValueError:
                payload = None
            code = payload.get("code") if isinstance(payload, dict) else None
            entry["code"] = code
            if validate is not None and code == "0":
                validate(payload["data"])
            raw_name = f"{endpoint.rsplit('/', 1)[-1]}-{len(self.attempts):04}.json"
            if endpoint == "archive":
                raw_name = filename if response.status_code == 200 else f"archive-{len(self.attempts):04}.error.txt"
            target = self.output / raw_name
            target.write_bytes(response.content)
            entry["file"] = target.name
            entry["sha256"] = hashlib.sha256(response.content).hexdigest()
            if response.status_code == 429 or response.status_code >= 500 or code in {"50011", "50040"}:
                if attempt < 2:
                    retry_after = response.headers.get("Retry-After", "")
                    time.sleep(max(2**attempt, int(retry_after) if retry_after.isdecimal() else 0))
                    continue
            if response.status_code != 200 or (endpoint != "archive" and code != "0"):
                raise DiscoveryError(f"{endpoint}: HTTP {response.status_code}, OKX {code}: "
                                     f"{(payload or {}).get('msg', '')}")
            return payload["data"] if endpoint != "archive" else (response.content, entry)
        raise AssertionError("retry loop must return or raise")

    def instruments(self, kind, inst=None):
        params = {"instType": kind}
        if inst:
            params["instId"] = inst
        return self._get(INSTRUMENTS, BASE + INSTRUMENTS, params)

    def _history(self, endpoint, inst, after, before, limit, time_field, **params):
        if type(after) is not int or after <= 0:
            raise ValueError("history requires a positive after bound in Unix milliseconds")
        assert_before_holdout(after)
        if before is not None:
            if type(before) is not int or before <= 0:
                raise ValueError("before must be a positive Unix millisecond timestamp")
            assert_before_holdout(before)
            if before >= after:
                raise ValueError("before must be older than after")
            params["before"] = str(before)
        params.update(instId=inst, after=str(after), limit=str(limit))

        def validate(rows):
            for row in rows:
                stamp = int(row[time_field])
                assert_before_holdout(stamp)
                if stamp >= after or (before is not None and stamp <= before):
                    raise DiscoveryError(f"{endpoint}: returned timestamp outside requested bounds")

        return self._get(endpoint, BASE + endpoint, params, upper=after, validate=validate)

    def candles(self, inst, after, before=None, limit=300):
        return self._history(CANDLES, inst, after, before, limit, 0, bar="1m")

    def funding(self, inst, after, before=None, limit=400):
        return self._history(FUNDING, inst, after, before, limit, "fundingTime")

    def catalog(self, module, kind, start: date, end: date, monthly=False, inst="ANY"):
        begin_ms, _ = period_bounds(start, monthly)
        period_bounds(end, monthly)
        end_ms = midnight(end)
        assert_before_holdout(end_ms)
        if begin_ms > end_ms:
            raise ValueError("catalog start must precede end")
        symbol_key = "instIdList" if kind == "SPOT" else "instFamilyList"
        params = {"module": str(module), "instType": kind, symbol_key: inst,
                  "dateAggrType": "monthly" if monthly else "daily",
                  "begin": str(begin_ms), "end": str(end_ms)}
        return self._get(CATALOG, BASE + CATALOG, params, upper=end_ms)

    def archive(self, kind, inst, day):
        url = archive_url(kind, inst, day)
        _, end = period_bounds(day, monthly=kind == "funding")
        filename = url.rsplit("/", 1)[-1]
        target = self.output / filename
        if target.exists():
            body = target.read_bytes()
            seconds = None
        else:
            if len(self.samples) >= 2:
                raise ValueError("at most two archive sample URLs are allowed")
            self.samples.add(url)
            body, entry = self._get("archive", url, filename=filename, upper=end)
            seconds = entry["seconds"]
        return {"url": url, "file": filename, "bytes": len(body), "seconds": seconds,
                "sha256": hashlib.sha256(body).hexdigest()}
