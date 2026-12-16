"""Build the Stage 0 snapshot a bundle at a time."""

import csv
import re
import time
from collections import Counter
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as arrow_csv
import pyarrow.parquet as pq

from .market_data_archives import (
    LAST_LABEL, PRODUCTS, RAW_MANIFEST, checked_url, exclusive_lock, file_window, labels, read_json, sha256, write_json,
)
from .universe import in_universe

CANDLE_FIELDS = (
    "instrument_name", "open", "high", "low", "close", "vol", "vol_ccy", "vol_quote", "open_time", "confirm",
)
FUNDING_FIELDS = ("instrument_name", "funding_rate", "funding_time")
MINUTE_MS = 60_000
CANDLE_SCHEMA = pa.schema([("inst_id", pa.string()), ("open_time", pa.int64())] + [
    (name, pa.float64()) for name in ("open", "high", "low", "close", "base_volume", "quote_volume")
])
FUNDING_SCHEMA = pa.schema([
    ("inst_id", pa.string()), ("funding_time", pa.int64()), ("funding_rate", pa.float64()),
])
CONFLICT_SCHEMA = pa.schema([("inst_id", pa.string()), ("open_time", pa.int64())])
ROSTER_SCHEMA = pa.schema([
    ("product", pa.string()), ("inst_id", pa.string()), ("first_open_time", pa.int64()),
    ("last_open_time", pa.int64()), ("bar_count", pa.int64()), ("bundle_days_present", pa.int32()),
])
BUNDLE_SYMBOL = {
    "SPOT": re.compile(r"(?P<base>[A-Z0-9]+)-USDT(?:#OLD#[0-9]+)?"),
    "SWAP": re.compile(r"(?P<base>[A-Z0-9]+)-USDT-SWAP(?:#OLD#[0-9]+)?"),
}


def utc_date(ms: int) -> date:
    return datetime.fromtimestamp(ms / 1000, UTC).date()


def bundle_in_universe(inst: str, kind: str) -> bool:
    match = BUNDLE_SYMBOL[kind].fullmatch(inst)
    if match is None:
        return False
    base = match["base"]
    return in_universe({"instType": kind, "baseCcy": base, "quoteCcy": "USDT",
                        "uly": f"{base}-USDT", "settleCcy": "USDT", "ctType": "linear"})


def volume_columns(kind: str) -> tuple[str, str]:
    return {"SPOT": ("vol", "vol_quote"), "SWAP": ("vol_ccy", "vol_quote")}[kind]


def read_bundle(path: Path) -> pa.Table:
    """Read text fields unchanged, including empty strings and literal NAN."""
    tables = []
    with ZipFile(path) as archive:
        members = sorted(name for name in archive.namelist() if name.lower().endswith(".csv"))
        if not members:
            raise ValueError(f"no CSV in {path}")
        for name in members:
            content = archive.read(name)
            header = content[:content.index(b"\n")].decode("utf-8-sig").strip()
            [columns] = csv.reader([header])
            tables.append(arrow_csv.read_csv(
                pa.BufferReader(content),
                convert_options=arrow_csv.ConvertOptions(
                    column_types={col: pa.string() for col in columns}, strings_can_be_null=False,
                ),
            ))
    return pa.concat_tables(tables)


def eligible_rows(source: pa.Table, kind: str, label: date, time_column: str) -> pa.Table:
    start, end = file_window(label)
    stamps = pc.cast(source[time_column], pa.int64())
    limits = pc.min_max(stamps).as_py()
    if limits["min"] is not None and (limits["min"] < start or limits["max"] >= end):
        raise ValueError(f"{time_column} outside UTC+8 archive day {label}: {limits}")
    instruments = [inst for inst in pc.unique(source["instrument_name"]).to_pylist()
                   if bundle_in_universe(inst, kind)]
    return source.append_column("_stamp", stamps).filter(
        pc.is_in(source["instrument_name"], value_set=pa.array(instruments, type=pa.string()))
    )


def remove_duplicates(rows: pa.Table) -> tuple[pa.Table, pa.Table, int, int]:
    """Count extra exact copies first, then discard every remaining variant of a conflict."""
    stamps = rows["_stamp"].to_numpy()
    if len(stamps) < 2:
        return rows, rows.slice(0, 0), 0, 0
    inst_names = rows["instrument_name"]
    codes = pc.index_in(inst_names, value_set=pc.unique(inst_names)).to_numpy()
    offsets = stamps - stamps.min()
    keys = codes.astype(np.int64) * (offsets.max() + 1) + offsets
    repeated = np.flatnonzero(pd.Index(keys).duplicated(keep=False))
    if not len(repeated):
        return rows, rows.slice(0, 0), 0, 0
    subset = rows.take(repeated)
    # Compare the original field text using integer dictionaries. Converting
    # duplicate-heavy files to Python strings is substantially more expensive.
    encoded = {name: pc.index_in(subset[name], value_set=pc.unique(subset[name])).to_numpy()
               for name in rows.column_names if name != "_stamp"}
    exact = pd.DataFrame(encoded, copy=False).duplicated().to_numpy()
    unique = repeated[~exact]
    conflict = pd.Index(keys[unique]).duplicated(keep=False)
    variants = unique[conflict]
    keep = np.ones(len(rows), dtype=bool)
    keep[repeated[exact]] = False
    keep[variants] = False
    first_variant = variants[~pd.Index(keys[variants]).duplicated()]
    conflict_keys = rows.take(first_variant).select(["instrument_name", "_stamp"])
    return rows.filter(keep), conflict_keys, int(exact.sum()), len(variants)


def numeric_column(column, name: str):
    values = pc.cast(column, pa.float64())
    if pc.any(pc.invert(pc.is_finite(values))).as_py():
        raise ValueError(f"non-finite numeric value in {name}")
    return values


def blank_volume(column):
    return pc.is_in(column, value_set=pa.array(["", "None", "NULL", "null"]))


@dataclass
class CandleDay:
    bars: pa.Table
    conflicts: pa.Table
    instruments: list[str]
    exact_duplicates: int
    conflicting_variants: int
    legacy_spot_quote_rows: int


def clean_candles(source: pa.Table, kind: str, label: date) -> CandleDay:
    if set(source.column_names) != set(CANDLE_FIELDS):
        raise ValueError(f"unexpected candle schema: {source.column_names}")
    eligible = eligible_rows(source, kind, label, "open_time")
    instruments = pc.unique(eligible["instrument_name"]).to_pylist()
    stamps = eligible["_stamp"].to_numpy()
    if np.any(stamps % MINUTE_MS):
        raise ValueError(f"off-grid candle timestamp on {label}")
    rows, conflicts, exact, variants = remove_duplicates(eligible)
    base, quote = volume_columns(kind)
    quote_values = rows[quote]
    legacy_count = 0
    if kind == "SPOT":
        legacy = pc.and_(blank_volume(quote_values), pc.invert(blank_volume(rows["vol_ccy"])))
        legacy_count = pc.sum(legacy).as_py() or 0
        quote_values = pc.if_else(legacy, rows["vol_ccy"], quote_values)
    # Some archive versions omit a volume field. Preserve missing data as null.
    base_values = pc.if_else(blank_volume(rows[base]), None, rows[base])
    quote_values = pc.if_else(blank_volume(quote_values), None, quote_values)
    bars = pa.Table.from_arrays(
        [rows["instrument_name"], rows["_stamp"]] +
        [numeric_column(rows[name], name) for name in ("open", "high", "low", "close")] +
        [numeric_column(base_values, base), numeric_column(quote_values, quote)],
        schema=CANDLE_SCHEMA,
    ).sort_by([("inst_id", "ascending"), ("open_time", "ascending")])
    conflict_table = pa.Table.from_arrays(
        [conflicts["instrument_name"], conflicts["_stamp"]], schema=CONFLICT_SCHEMA
    ).sort_by([("inst_id", "ascending"), ("open_time", "ascending")])
    return CandleDay(bars, conflict_table, instruments, exact, variants, legacy_count)


def clean_funding(source: pa.Table, label: date):
    if set(source.column_names) != set(FUNDING_FIELDS):
        raise ValueError(f"unexpected funding schema: {source.column_names}")
    eligible = eligible_rows(source, "SWAP", label, "funding_time")
    rows, conflicts, exact, variants = remove_duplicates(eligible)
    table = pa.Table.from_arrays(
        [rows["instrument_name"], rows["_stamp"], numeric_column(rows["funding_rate"], "funding_rate")],
        schema=FUNDING_SCHEMA,
    ).sort_by([("inst_id", "ascending"), ("funding_time", "ascending")])
    return table, {"exact_duplicate_rows": exact, "conflict_minutes": len(conflicts),
                   "conflicting_distinct_rows": variants}


def snapshot_manifest(output: Path, raw_manifest: Path) -> dict:
    # Adapted from the predecessor snapshot's file-hash manifest and staged publication.
    return {"raw_manifest_sha256": sha256(raw_manifest), "files": {
        file.relative_to(output).as_posix(): {"bytes": file.stat().st_size, "sha256": sha256(file)}
        for file in sorted(output.rglob("*")) if file.is_file() and file != output / "manifest.json"
    }}


def raw_inventory(raw: Path) -> dict:
    manifest = read_json(raw / RAW_MANIFEST)["products"]
    if set(manifest) != set(PRODUCTS):
        raise ValueError("raw inventory does not match the approved products")
    for name, section in manifest.items():
        product = PRODUCTS[name]
        fetched = set(section["files"])
        catalog_missing = set(section["missing_catalog"])
        cdn_missing = set(section["unavailable_cdn"])
        expected = {day.isoformat() for day in labels(product.first, LAST_LABEL)}
        if fetched | catalog_missing | cdn_missing != expected or (
            len(fetched) + len(catalog_missing) + len(cdn_missing) != len(expected)
        ):
            raise ValueError(f"raw fetch incomplete or labels overlap for {name}")
        for label, item in section["files"].items():
            checked_url(product, date.fromisoformat(label), item)
            if item["label"] != label:
                raise ValueError(f"wrong raw label in manifest for {name} {label}")
    return manifest


def writer(path: Path, schema: pa.Schema):
    path.parent.mkdir(parents=True, exist_ok=True)
    return pq.ParquetWriter(path, schema, compression="zstd", compression_level=1)


def loaded_days(raw, name, items, cleaner, workers):
    def load(pair):
        key, item = pair
        label = date.fromisoformat(key)
        try:
            day = cleaner(read_bundle(raw / name / item["filename"]), PRODUCTS[name].kind, label)
        except (ValueError, pa.ArrowException) as exc:
            raise ValueError(f"{name} {label}: {exc}") from exc
        return key, item, day

    if workers == 1:
        for pair in items:
            yield load(pair)
        return
    source = iter(items)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = deque()
        for _ in range(workers):
            try:
                pending.append(pool.submit(load, next(source)))
            except StopIteration:
                break
        while pending:
            yield pending.popleft().result()
            try:
                pending.append(pool.submit(load, next(source)))
            except StopIteration:
                pass


def candle_days(raw, output, name, items, total, conflict_writer, cleaner=clean_candles,
                schema=CANDLE_SCHEMA, workers=1):
    roster = {}
    annual = {}
    metrics = Counter()
    worst = []
    open_month = None
    months = ExitStack()
    try:
        for index, (key, item, day) in enumerate(loaded_days(raw, name, items, cleaner, workers), 1):
            label = date.fromisoformat(key)
            start, end = file_window(label)
            bars = day.bars
            metrics.update(bars=len(bars), instrument_days=len(day.instruments),
                           exact_duplicate_rows=day.exact_duplicates, conflict_minutes=len(day.conflicts),
                           conflicting_distinct_rows=day.conflicting_variants,
                           legacy_spot_quote_rows=day.legacy_spot_quote_rows,
                           null_base_volume=bars["base_volume"].null_count if "base_volume" in bars.column_names else 0,
                           null_quote_volume=bars["quote_volume"].null_count if "quote_volume" in bars.column_names else 0,
                           null_contracts=bars["contracts"].null_count if "contracts" in bars.column_names else 0)
            if len(day.conflicts):
                conflict_writer.write_table(day.conflicts.append_column(
                    "product", pa.array([name] * len(day.conflicts), type=pa.string())
                ))
            grouped = bars.group_by("inst_id", use_threads=False).aggregate(
                [("open_time", "min"), ("open_time", "max"), ("open_time", "count")]
            )
            counts = {row["inst_id"]: row for row in grouped.to_pylist()}
            for inst in day.instruments:
                entry = roster.setdefault(inst, [None, None, 0, 0])
                entry[3] += 1
                row = counts.get(inst)
                count = row["open_time_count"] if row else 0
                if count != 1440:
                    metrics["short_instrument_days"] += 1
                    worst.append((count, inst, key))
                if row:
                    first, last = row["open_time_min"], row["open_time_max"]
                    if entry[0] is None:
                        entry[0] = first
                    entry[1] = last
                    entry[2] += count
            # A UTC+8 file can cross a UTC month and year boundary.
            first_month, last_month = utc_date(start).strftime("%Y-%m"), utc_date(end - 1).strftime("%Y-%m")
            if first_month == last_month:
                partitions = [(first_month, bars)]
            else:
                midnight_utc = end - 16 * 3_600_000
                previous = pc.less(bars["open_time"], midnight_utc)
                partitions = [(first_month, bars.filter(previous)), (last_month, bars.filter(pc.invert(previous)))]
            for month, partition in partitions:
                if not len(partition):
                    continue
                annual.setdefault(month[:4], set()).update(pc.unique(partition["inst_id"]).to_pylist())
                if month != open_month:
                    months.close()
                    month_writer = months.enter_context(writer(output / name / f"month={month}" / "part.parquet",
                                                              schema))
                    open_month = month
                month_writer.write_table(partition)
            if index % 100 == 0 or index == total:
                print(f"Build {name}: {index}/{total}", flush=True)
            worst = sorted(worst)[:20]
    finally:
        months.close()
    entries = [dict(zip(ROSTER_SCHEMA.names, (name, inst, *values))) for inst, values in sorted(roster.items())]
    return entries, {
        **dict(metrics),
        "worst_instrument_days": [{"bars": count, "inst_id": inst, "label": key}
                                  for count, inst, key in sorted(worst)[:20]],
        "yearly_instrument_ids": {year: sorted(ids) for year, ids in sorted(annual.items())},
    }


def follow_archives(raw: Path, name: str, section: dict):
    """Yield only archives already published to the atomic raw manifest."""
    for label in labels(PRODUCTS[name].first, LAST_LABEL):
        key = label.isoformat()
        while True:
            item = section["files"].get(key)
            if item is not None:
                checked_url(PRODUCTS[name], label, item)
                if item["label"] != key:
                    raise ValueError(f"wrong raw label in manifest for {name} {label}")
                yield key, item
                break
            if key in section["missing_catalog"] or key in section["unavailable_cdn"]:
                break
            time.sleep(1)
            section = read_json(raw / RAW_MANIFEST)["products"][name]


def build(raw: Path, destination: Path, follow: bool = False):
    destination.parent.mkdir(parents=True, exist_ok=True)
    lock_path = destination.with_name(f".{destination.name}.lock")
    with exclusive_lock(lock_path):
        if destination.exists():
            raise FileExistsError(f"snapshot destination already exists: {destination}")
        _build(raw, destination, follow)


def _build(raw: Path, destination: Path, follow: bool):
    manifest_path = raw / RAW_MANIFEST
    inventory = read_json(manifest_path)["products"] if follow else raw_inventory(raw)
    initial_manifest = None if follow else sha256(manifest_path)
    consumed = {name: {} for name in PRODUCTS}

    def items(name):
        section = inventory[name]
        source = follow_archives(raw, name, section) if follow else sorted(section["files"].items())
        for key, item in source:
            consumed[name][key] = item
            yield key, item

    with TemporaryDirectory(dir=destination.parent, prefix=".stage-0-") as temp:
        output = Path(temp) / "snapshot"
        output.mkdir()
        coverage = {}
        roster = []
        with writer(output / "conflicts.parquet", CONFLICT_SCHEMA.append(pa.field("product", pa.string()))) as sink:
            for name in ("spot_candles", "swap_candles"):
                product = PRODUCTS[name]
                total = (LAST_LABEL - product.first).days + 1 - len(inventory[name]["missing_catalog"])
                entries, stats = candle_days(raw, output, name, items(name), total, sink)
                roster.extend(entries)
                coverage[name] = stats
        pq.write_table(pa.Table.from_pylist(roster, schema=ROSTER_SCHEMA), output / "roster.parquet", compression="zstd")
        funding_stats = Counter()
        with writer(output / "funding.parquet", FUNDING_SCHEMA) as sink:
            for key, item in items("swap_funding"):
                table, stats = clean_funding(read_bundle(raw / "swap_funding" / item["filename"]),
                                             date.fromisoformat(key))
                funding_stats.update(stats)
                funding_stats["settlements"] += len(table)
                if len(table):
                    sink.write_table(table)
        coverage["swap_funding"] = dict(funding_stats)
        before_finalize = sha256(manifest_path)
        final_inventory = raw_inventory(raw)
        for name, section in final_inventory.items():
            if consumed[name] != section["files"]:
                raise ValueError(f"raw files changed during build for {name}")
            coverage[name].update(missing_catalog=section["missing_catalog"], unavailable_cdn=section["unavailable_cdn"])
        write_json(output / "coverage.json", coverage)
        manifest = snapshot_manifest(output, manifest_path)
        if manifest["raw_manifest_sha256"] != before_finalize or (
            initial_manifest is not None and initial_manifest != before_finalize
        ):
            raise ValueError("raw manifest changed during build")
        write_json(output / "manifest.json", manifest)
        output.rename(destination)
    print(f"Snapshot {destination}: {sha256(destination / 'manifest.json')}", flush=True)
