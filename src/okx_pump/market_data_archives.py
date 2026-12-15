"""Acquire the approved, date-bounded OKX daily archive bundles."""

import hashlib
import json
import os
import shutil
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from errno import EACCES, EAGAIN, EDEADLK
from itertools import chain
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile

import requests

from .discovery import Discovery, midnight
from .guard import assert_before_holdout, timestamp_ms

LAST_LABEL = date(2023, 5, 31)
DEVELOPMENT_END = timestamp_ms("2023-05-31T16:00:00Z")
DAY_MS = 86_400_000
UTC_OFFSET_MS = 8 * 3_600_000
RAW_MANIFEST = "manifest.json"


@dataclass(frozen=True)
class Product:
    prefix: str
    tree: str
    kind: str
    module: int
    first: date


PRODUCTS = {
    "spot_candles": Product("allspot-candlesticks", "candlesticks", "SPOT", 2, date(2020, 1, 2)),
    "swap_candles": Product("allswap-candlesticks", "candlesticks", "SWAP", 2, date(2021, 9, 1)),
    "swap_funding": Product("allswap-fundingrates", "swaprates", "SWAP", 3, date(2021, 9, 1)),
}


def file_window(label: date) -> tuple[int, int]:
    start = midnight(label) - UTC_OFFSET_MS
    end = start + DAY_MS
    if end > DEVELOPMENT_END:
        raise ValueError("archive file ends after the development cutoff")
    assert_before_holdout(end)
    return start, end


def file_name(product: Product, label: date) -> str:
    return f"{product.prefix}-{label.isoformat()}.zip"


def labels(first: date, last: date):
    for offset in range((last - first).days + 1):
        yield first + timedelta(days=offset)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path: Path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes((json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    for attempt in range(5):
        try:
            temporary.replace(path)
            break
        except PermissionError:
            if attempt == 4:
                raise
            # A concurrent reader can briefly hold a Windows sharing lock.
            time.sleep(0.05 * 2**attempt)


def read_json(path: Path):
    return json.loads(path.read_bytes())


@contextmanager
def exclusive_lock(path: Path):
    """Serialize publishers while letting the OS release locks on interruption."""
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            while True:
                handle.seek(0)
                try:
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError as exc:
                    if exc.errno not in {EACCES, EAGAIN, EDEADLK}:
                        raise
                    time.sleep(1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield


def checked_url(product: Product, label: date, item: dict) -> str:
    file_window(label)
    name = file_name(product, label)
    url = urlsplit(item["url"])
    expected = f"/cdn/okex/traderecords/{product.tree}/daily/{label:%Y%m%d}/{name}"
    if (item["filename"] != name or url.scheme != "https" or url.netloc != "static.okx.com"
            or url.path != expected or url.fragment
            or (url.query and not (url.query.startswith("v=") and url.query[2:].isdecimal()))):
        raise ValueError(f"unexpected archive URL for {name}: {item['url']}")
    return item["url"]


class MissingArchive(RuntimeError):
    """The catalog listed a ZIP that the CDN did not serve."""


class ArchiveClient:
    def __init__(self, session=None):
        self.session = session if session is not None else requests.Session()
        if session is None:
            self.session.trust_env = False
        self.last_start = float("-inf")

    def download(self, directory, product, label, item, pinned=None):
        url = checked_url(product, label, item)
        target = directory / file_name(product, label)
        if pinned and target.is_file() and target.stat().st_size == pinned["bytes"]:
            if sha256(target) == pinned["sha256"]:
                return pinned
        temporary = target.with_suffix(".part")
        for attempt in range(5):
            time.sleep(max(0, self.last_start + 1.01 - time.monotonic()))
            self.last_start = time.monotonic()
            retry_after = 0
            try:
                with self.session.get(url, stream=True, timeout=(10, 90), allow_redirects=False) as response:
                    status = response.status_code
                    if status in {404, 410}:
                        raise MissingArchive(f"HTTP {status} for {target.name}")
                    if status == 429 or status >= 500:
                        retry_after = response.headers.get("Retry-After", "")
                        retry_after = int(retry_after) if retry_after.isdecimal() else 0
                        raise requests.HTTPError(f"HTTP {status} for {target.name}")
                    if status != 200:
                        raise ValueError(f"HTTP {status} for {target.name}")
                    digest = hashlib.sha256()
                    with temporary.open("wb") as stream:
                        for chunk in response.iter_content(1024 * 1024):
                            stream.write(chunk)
                            digest.update(chunk)
                # Refuse HTML or a partial download before pinning its bytes.
                with ZipFile(temporary) as archive:
                    if not any(name.lower().endswith(".csv") for name in archive.namelist()):
                        raise ValueError(f"archive contains no CSV: {target.name}")
                size = temporary.stat().st_size
                if pinned and digest.hexdigest() != pinned["sha256"]:
                    raise ValueError(f"server no longer supplies the pinned ZIP: {target.name}")
                temporary.replace(target)
                return {"label": label.isoformat(), "url": url, "bytes": size,
                        "sha256": digest.hexdigest(), "sizeMB": item["sizeMB"], "filename": target.name}
            except requests.RequestException:
                if attempt == 4:
                    raise
                time.sleep(max(2**attempt, retry_after))
            finally:
                temporary.unlink(missing_ok=True)


def inventory(raw: Path, name: str, product: Product):
    directory = raw / "catalog" / name
    client = Discovery(raw / "catalog" / f"{name}-responses")
    directory.mkdir(parents=True, exist_ok=True)
    catalog = {}
    # OKX limits daily granularity to ten inclusive labels per request.
    for start in list(labels(product.first, LAST_LABEL))[::10]:
        end = min(start + timedelta(days=9), LAST_LABEL)
        file_window(start)
        file_window(end)
        cache = directory / f"{start.isoformat()}.json"
        if cache.exists():
            response = read_json(cache)
        else:
            response = client.catalog(product.module, product.kind, start, end)
            write_json(cache, response)
        expected = {file_name(product, label): label for label in labels(start, end)}
        for block in response:
            for group in block["details"]:
                for item in group["groupDetails"]:
                    label = expected.get(item["filename"])
                    if label is not None:
                        checked_url(product, label, item)
                        if label in catalog and catalog[label] != item:
                            raise ValueError(f"conflicting catalog entries for {name} {label}")
                        catalog[label] = item
    return catalog


def fetch(raw: Path):
    started = time.monotonic()
    raw.mkdir(parents=True, exist_ok=True)
    catalogs = {}
    for name, product in PRODUCTS.items():
        catalogs[name] = inventory(raw, name, product)
        print(f"Catalog {name}: {len(catalogs[name])} files", flush=True)
    estimate = sum(Decimal(item["sizeMB"]) for catalog in catalogs.values() for item in catalog.values())
    # Round each catalog figure up by 0.01 MB to cover its displayed precision.
    estimated_bytes = int(estimate * 2**20) + 10_486 * sum(map(len, catalogs.values()))
    free = shutil.disk_usage(raw).free
    print(f"Free disk {free:,} bytes, archive estimate {estimated_bytes:,} bytes", flush=True)
    if free < 3 * estimated_bytes:
        raise OSError("free disk space is below three times the archive estimate")
    path = raw / RAW_MANIFEST
    previous = read_json(path) if path.exists() else {}
    manifest = {"products": {}}
    for name, catalog in catalogs.items():
        product = PRODUCTS[name]
        prior = previous.get("products", {}).get(name, {}).get("files", {})
        if set(prior) - {day.isoformat() for day in catalog}:
            raise ValueError(f"catalog omitted a previously pinned {name} archive")
        manifest["products"][name] = {
            "files": prior,
            "missing_catalog": [day.isoformat() for day in labels(product.first, LAST_LABEL) if day not in catalog],
            "unavailable_cdn": {},
        }
    write_json(path, manifest)
    client = ArchiveClient()
    work = {name: sorted(catalog.items()) for name, catalog in catalogs.items()}
    # Fetch one example of each schema up front, then walk each product in date order.
    jobs = chain(((name, items[:1]) for name, items in work.items()),
                 ((name, items[1:]) for name, items in work.items()))
    progress = dict.fromkeys(PRODUCTS, 0)
    for name, items in jobs:
        product = PRODUCTS[name]
        directory = raw / name
        directory.mkdir(exist_ok=True)
        section = manifest["products"][name]
        for label, item in items:
            key = label.isoformat()
            try:
                metadata = client.download(directory, product, label, item, section["files"].get(key))
            except MissingArchive as exc:
                if key in section["files"]:
                    raise
                section["unavailable_cdn"][key] = str(exc)
            else:
                section["files"][key] = metadata
            write_json(path, manifest)
            progress[name] += 1
            index = progress[name]
            if index == 1 or index % 50 == 0 or index == len(catalogs[name]):
                print(f"Fetch {name}: {index}/{len(catalogs[name])}", flush=True)
    print(f"Fetch completed in {time.monotonic() - started:.2f}s", flush=True)
