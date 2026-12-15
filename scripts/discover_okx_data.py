"""Collect bounded OKX P0 discovery evidence."""

import argparse
import csv
import io
import json
import time
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

import pyarrow as pa
import pyarrow.parquet as pq

from okx_pump.discovery import CANDLES, Discovery, DiscoveryError, midnight
from okx_pump.guard import HOLDOUT_MS, assert_before_holdout
from okx_pump.universe import in_universe

SAMPLES = (
    "BTC-USDT", "ETH-USDT", "DOGE-USDT", "SHIB-USDT", "XCH-USDT",
    "BTC-USDT-SWAP", "ETH-USDT-SWAP", "DOGE-USDT-SWAP", "SHIB-USDT-SWAP", "LUNA-USDT-SWAP",
)
MINUTE = 60_000
DAY = 1440 * MINUTE
TRADE_SAMPLE_DAY = date(2021, 9, 1)
TRADE_SAMPLE_INST = "XCH-USDT"
FUNDING_SAMPLE_MONTH = date(2022, 3, 1)


def iso(ms):
    return datetime.fromtimestamp(ms / 1000, UTC).isoformat() if ms is not None else None


def attempt(function, *args, **kwargs):
    try:
        return function(*args, **kwargs)
    except DiscoveryError as exc:
        return {"error": str(exc)}


def page_stats(rows, time_field=0):
    if isinstance(rows, dict):
        return rows
    stamps = [int(row[time_field]) for row in rows]
    return {"rows": len(rows), "oldest": iso(min(stamps, default=None)),
            "newest": iso(max(stamps, default=None))}


def inventory(client):
    result = {}
    for kind in ("SPOT", "SWAP"):
        rows = attempt(client.instruments, kind)
        if isinstance(rows, dict):
            result[kind] = rows
            continue
        live = [row for row in rows if row.get("state") == "live" and in_universe(row)]
        result[kind] = {
            "returned": len(rows), "states": dict(Counter(row["state"] for row in rows)),
            "live": len(live), "live_with_list_time": sum(bool(row.get("listTime")) for row in live),
            "live_listed_before_holdout": sum(0 < int(row.get("listTime") or 0) < HOLDOUT_MS for row in live),
            "live_with_exp_time": sum(bool(row.get("expTime")) for row in live),
            "live_listing_ms": {row["instId"]: int(row.get("listTime") or 0) for row in live},
        }
    return result


def candle_depth(client, inst):
    end_page = client.candles(inst, HOLDOUT_MS - 1)
    on_jan_1 = client.candles(inst, midnight(date(2020, 1, 2)), midnight(date(2020, 1, 1)) - 1)
    info = {"end_page": page_stats(end_page), "jan_1": page_stats(on_jan_1)}
    if not end_page:
        return info
    # Adapted from the predecessor's probe_history. Use a prefix existence
    # search so a sparse series cannot look empty just because of a gap.
    low = midnight(date(2010, 1, 1)) // MINUTE
    high = min(int(row[0]) for row in end_page) // MINUTE
    if client.candles(inst, low * MINUTE + 1, limit=1):
        return dict(info, boundary_error="search floor already has data")
    while high - low > 1:
        middle = (low + high) // 2
        page = client.candles(inst, middle * MINUTE + 1, limit=1)
        if page:
            high = middle
        else:
            low = middle
    empty = client.candles(inst, low * MINUTE + 1, limit=1)
    first = client.candles(inst, high * MINUTE + 1, limit=1)
    if empty or not first or int(first[0][0]) != high * MINUTE:
        return dict(info, boundary_error="adjacent probes did not confirm a stable boundary")
    return dict(info, first_bar=iso(int(first[0][0])), empty_after=iso(low * MINUTE + 1),
                first_nonempty_after=iso(high * MINUTE + 1))


def candle_window(client, inst, start, end):
    bars = {}
    while end > start:
        rows = client.candles(inst, end, start - 1)
        if not rows:
            break
        for row in rows:
            bars[int(row[0])] = tuple(Decimal(row[i]) for i in (1, 2, 3, 4, 5, 7))
        end = min(int(row[0]) for row in rows)
    return bars


def empty_minutes(bars, start, end):
    flat = [stamp for stamp, values in sorted(bars.items())
            if not values[4] and not values[5] and len(set(values[:4])) == 1]
    matches_previous = sum(stamp - MINUTE in bars and bars[stamp][0] == bars[stamp - MINUTE][3]
                           for stamp in flat)
    return {"rows": len(bars), "missing": (end - start) // MINUTE - len(bars),
            "flat_zero_volume": len(flat),
            "flat_at_previous_close": matches_previous, "examples": [iso(ts) for ts in flat[:3]]}


def archive_csv(output, sample, time_column):
    with ZipFile(output / sample["file"]) as archive:
        [name] = [member for member in archive.namelist() if member.endswith(".csv")]
        with io.TextIOWrapper(archive.open(name), encoding="utf-8-sig", newline="") as source:
            reader = csv.DictReader(source)
            columns, rows = reader.fieldnames, list(reader)
    times = [int(row[time_column]) for row in rows]
    for stamp in times:
        assert_before_holdout(stamp)
    sample.update(member=name, columns=columns, rows=len(rows), oldest=iso(min(times)), newest=iso(max(times)))
    return rows


def compare_trades(client, trades):
    # The dated trade file runs midnight to midnight in UTC+8.
    start = midnight(TRADE_SAMPLE_DAY) - 8 * 60 * MINUTE
    end = start + DAY
    grouped = defaultdict(list)
    for trade in trades:
        stamp = int(trade["created_time"])
        if not start <= stamp < end or trade["instrument_name"] != TRADE_SAMPLE_INST:
            raise DiscoveryError("trade outside the requested instrument or archive day")
        grouped[stamp // MINUTE * MINUTE].append(
            (stamp, int(trade["trade_id"]), Decimal(trade["price"]), Decimal(trade["size"]))
        )
    reconstructed = {}
    for minute, group in grouped.items():
        group.sort()
        prices = [price for _, _, price, _ in group]
        base = sum(size for _, _, _, size in group)
        quote = sum(price * size for _, _, price, size in group)
        reconstructed[minute] = prices[0], max(prices), min(prices), prices[-1], base, quote
    rest = candle_window(client, TRADE_SAMPLE_INST, start, end)
    common = reconstructed.keys() & rest.keys()
    return {
        "instrument": TRADE_SAMPLE_INST, "start": iso(start), "end_exclusive": iso(end),
        "rest_rows": len(rest), "trade_derived_rows": len(reconstructed), "same_open_time": len(common),
        "exact_ohlc_base": sum(rest[ts][:5] == reconstructed[ts][:5] for ts in common),
        "exact_ohlc_base_quote": sum(rest[ts] == reconstructed[ts] for ts in common),
        "rest_only_zero_volume": sum(not rest[ts][4] for ts in rest.keys() - reconstructed.keys()),
        "rest_empty_minutes": empty_minutes(rest, start, end),
        "parquet_sample": parquet_size(rest),
    }


def parquet_size(bars):
    if not bars:
        return None
    rows = sorted(bars.items())
    names = ("open", "high", "low", "close", "volume_base", "volume_quote")
    table = {"open_time": pa.array([stamp for stamp, _ in rows], type=pa.timestamp("ms", tz="UTC"))}
    table.update({name: [float(values[index]) for _, values in rows] for index, name in enumerate(names)})
    sink = pa.BufferOutputStream()
    pq.write_table(pa.table(table), sink, compression="zstd")
    size = sink.getvalue().size
    return {"rows": len(rows), "bytes": size, "bytes_per_row": size / len(rows)}


def catalog_probes(client):
    probes = {
        "trades_2020": (1, "SPOT", date(2020, 1, 1), date(2020, 1, 1), False, "BTC-USDT"),
        "trades_aug_2021": (1, "SPOT", date(2021, 8, 31), date(2021, 8, 31), False, "BTC-USDT"),
        "trades_2021": (1, "SPOT", date(2021, 9, 1), date(2021, 9, 3), False, "BTC-USDT"),
        "trades_monthly": (1, "SPOT", date(2021, 9, 1), date(2021, 9, 1), True, "BTC-USDT"),
        "trades_thin": (1, "SPOT", date(2021, 9, 1), date(2021, 9, 1), False, "XCH-USDT"),
        "trades_delisted_swap": (1, "SWAP", date(2022, 5, 1), date(2022, 5, 8), False, "ANC-USDT"),
        "trades_delisted_spot": (1, "SPOT", date(2022, 2, 1), date(2022, 2, 8), False, "VIB-USDT"),
        "candles_may_2023": (2, "SPOT", date(2023, 5, 22), date(2023, 5, 31), False, "BTC-USDT"),
        "candles_early_spot": (2, "SPOT", date(2021, 7, 1), date(2021, 10, 1), True, "BTC-USDT"),
        "candles_early_swap": (2, "SWAP", date(2021, 7, 1), date(2021, 10, 1), True, "BTC-USDT"),
        "candles_daily_swap": (2, "SWAP", date(2023, 5, 22), date(2023, 5, 31), False, "BTC-USDT"),
        "candles_2020_spot": (2, "SPOT", date(2020, 1, 1), date(2020, 2, 1), True, "BTC-USDT"),
        "candles_2020_swap": (2, "SWAP", date(2020, 1, 1), date(2020, 2, 1), True, "BTC-USDT"),
        "candles_delisted_spot": (2, "SPOT", date(2021, 9, 1), date(2022, 2, 1), True, "VIB-USDT"),
        "candles_delisted_swap": (2, "SWAP", date(2022, 3, 1), date(2022, 5, 1), True, "ANC-USDT"),
        "funding_2019_2020": (3, "SWAP", date(2019, 12, 1), date(2020, 1, 1), True, "BTC-USDT"),
        "funding_2020_early": (3, "SWAP", date(2020, 2, 1), date(2020, 8, 1), True, "BTC-USDT"),
        "funding_2020_late": (3, "SWAP", date(2020, 8, 1), date(2021, 1, 1), True, "BTC-USDT"),
        "funding_2021": (3, "SWAP", date(2021, 1, 1), date(2021, 10, 1), True, "BTC-USDT"),
        "funding_boundary": (3, "SWAP", date(2021, 10, 1), date(2022, 5, 1), True, "BTC-USDT"),
        "funding_2023": (3, "SWAP", date(2022, 6, 1), date(2023, 1, 1), True, "BTC-USDT"),
        "funding_2023_tail": (3, "SWAP", date(2023, 2, 1), date(2023, 5, 1), True, "BTC-USDT"),
        "funding_delisted": (3, "SWAP", date(2022, 3, 1), date(2022, 5, 1), True, "ANC-USDT"),
        "funding_daily_all": (3, "SWAP", date(2023, 5, 30), date(2023, 5, 30)),
    }
    return {key: attempt(client.catalog, *args) for key, args in probes.items()}


def archive_inventory(client):
    """Sample the across-symbol daily index at three dates."""
    results = {}
    for kind in ("SPOT", "SWAP"):
        dates = {}
        for day in (date(2021, 9, 1), date(2022, 5, 1), date(2023, 5, 30)):
            response = attempt(client.catalog, 2, kind, day, day)
            dates[day.isoformat()] = catalog_files(response)
        results[kind] = dates
    return results


def catalog_files(response):
    if isinstance(response, dict):
        return response
    return [item for block in response for group in block["details"] for item in group["groupDetails"]]


def estimates(summary):
    start = midnight(date(2020, 1, 1))
    days = (HOLDOUT_MS - start) // DAY
    scenario_archive_start = midnight(date(2021, 9, 1)) - 8 * 60 * MINUTE
    caps = {}
    for kind, info in summary["universe"].items():
        if "error" in info:
            continue
        times = [stamp for stamp in info["live_listing_ms"].values() if 0 < stamp < HOLDOUT_MS]
        dense_rows = sum((HOLDOUT_MS - max(start, stamp)) // MINUTE for stamp in times)
        pre_archive = sum(max(0, scenario_archive_start - max(start, stamp)) // MINUTE for stamp in times)
        caps[kind] = {"surviving_ids": len(times), "dense_development_rows": dense_rows,
                      "dense_pre_archive_rows": pre_archive}
    rate = summary["candle_rate"]["successes_per_second"]
    dense = sum(cap["dense_development_rows"] for cap in caps.values())
    early = sum(cap["dense_pre_archive_rows"] for cap in caps.values())
    parquet = summary["trade_comparison"].get("parquet_sample")
    result = {
        "development_days": days, "live_survivor_scenario": caps,
        "dense_development_rows": dense,
        "projected_parquet_bytes": round(dense * parquet["bytes_per_row"]) if parquet else None,
        "rest_seconds_at_300_rows_per_request": dense / 300 / rate if rate else None,
        "pre_archive_rest_seconds_at_300_rows_per_request": early / 300 / rate if rate else None,
    }
    inventory = summary["archive_inventory"]
    daily_sizes = {}
    for day, spot in inventory["SPOT"].items():
        swap = inventory["SWAP"][day]
        if isinstance(spot, list) and spot and isinstance(swap, list) and swap:
            daily_sizes[day] = sum(float(item["sizeMB"]) for item in spot + swap)
    archive_days = (date(2023, 6, 1) - TRADE_SAMPLE_DAY).days
    result["daily_candle_archive_scenario"] = {
        "archive_days": archive_days,
        "requests": archive_days * 2,
        "observed_daily_bundle_mb": daily_sizes,
        "projected_mb_range": [archive_days * min(daily_sizes.values()),
                               archive_days * max(daily_sizes.values())] if daily_sizes else None,
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/discovery"))
    args = parser.parse_args()
    client = Discovery(args.output)
    summary = {"started_utc": datetime.now(UTC).isoformat(), "holdout_ms": HOLDOUT_MS}
    try:
        summary["universe"] = inventory(client)
        summary["delisted_metadata"] = {
            kind: attempt(client.instruments, kind, inst)
            for kind, inst in (("SPOT", "VIB-USDT"), ("SWAP", "ANC-USDT-SWAP"))
        }
        started = time.monotonic()
        summary["candles"] = {inst: attempt(candle_depth, client, inst) for inst in SAMPLES}
        elapsed = time.monotonic() - started
        candle_attempts = [request for request in client.attempts if request["endpoint"] == CANDLES]
        successes = sum(request.get("status") == 200 and request.get("code") == "0"
                        for request in candle_attempts)
        summary["candle_rate"] = {"attempts": len(candle_attempts), "successes": successes,
                                  "seconds": elapsed, "successes_per_second": successes / elapsed}
        summary["funding_rest"] = {
            inst: page_stats(attempt(client.funding, inst, HOLDOUT_MS - 1), "fundingTime")
            for inst in ("BTC-USDT-SWAP", "ETH-USDT-SWAP")
        }
        summary["catalog"] = catalog_probes(client)
        summary["archive_inventory"] = archive_inventory(client)
        trades = client.archive("trades", TRADE_SAMPLE_INST, TRADE_SAMPLE_DAY)
        funding = client.archive("funding", "BTC-USDT-SWAP", FUNDING_SAMPLE_MONTH)
        prior_attempts = args.output / "archive-bootstrap.json"
        if prior_attempts.exists():
            summary["sample_download_attempts"] = json.loads(prior_attempts.read_text(encoding="utf-8"))
        summary["samples"] = {"trades": trades, "funding": funding}
        trade_rows = archive_csv(args.output, trades, "created_time")
        archive_csv(args.output, funding, "funding_time")
        summary["trade_comparison"] = attempt(compare_trades, client, trade_rows)
        start = midnight(date(2023, 5, 30))
        bars = attempt(candle_window, client, "XCH-USDT", start, start + DAY)
        summary["thin_probe"] = bars if "error" in bars else empty_minutes(bars, start, start + DAY)
        summary["estimates"] = estimates(summary)
    finally:
        summary["requests"] = client.attempts
        (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.output / 'summary.json'}")


if __name__ == "__main__":
    main()
