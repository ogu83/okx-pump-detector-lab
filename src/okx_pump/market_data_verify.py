"""Rehash, cross-check and replay the Stage 0 development snapshot."""

from collections import Counter
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from random import Random

import pyarrow.compute as pc
import pyarrow.parquet as pq

from .discovery import Discovery, DiscoveryError
from .market_data_archives import (
    DEVELOPMENT_END, LAST_LABEL, PRODUCTS, RAW_MANIFEST, file_window, read_json, sha256, write_json,
)
from .market_data_build import (
    MINUTE_MS, build, bundle_in_universe, eligible_rows, raw_inventory, read_bundle, remove_duplicates,
    snapshot_manifest, utc_date, volume_columns,
)
from .universe import in_universe

VERIFY_SEED = 20261215
FUNDING_SWAPS = ("BTC-USDT-SWAP", "ETH-USDT-SWAP", "DOGE-USDT-SWAP", "ETC-USDT-SWAP")
FUNDING_INTERVAL = 8 * 3_600_000
SAMPLE_COUNTS = {"spot_candles": (3, 3, 2, 2), "swap_candles": (3, 4, 3)}


def iso(ms):
    return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%d %H:%M:%S")


def verify_raw(raw: Path, inventory: dict) -> int:
    count = 0
    for name, section in inventory.items():
        for item in section["files"].values():
            path = raw / name / item["filename"]
            if path.stat().st_size != item["bytes"] or sha256(path) != item["sha256"]:
                raise ValueError(f"raw ZIP does not match manifest: {path}")
            count += 1
    return count


def check_output_range(path: Path, column: str, lower: int, upper: int):
    file = pq.ParquetFile(path)
    metadata = file.metadata
    minimum = None
    maximum = None
    index = file.schema.names.index(column)
    for row_group in range(metadata.num_row_groups):
        stats = metadata.row_group(row_group).column(index).statistics
        if stats is None or stats.null_count or not stats.has_min_max:
            raise ValueError(f"missing range statistics or null timestamp in {path}")
        if stats.min < lower or stats.max >= upper:
            raise ValueError(f"timestamp outside development in {path}")
        minimum = stats.min if minimum is None else min(stats.min, minimum)
        maximum = stats.max if maximum is None else max(stats.max, maximum)
    return metadata.num_rows, minimum, maximum


def verify_ranges(output: Path, coverage: dict):
    result = {}
    for name in PRODUCTS:
        lower, _ = file_window(PRODUCTS[name].first)
        paths = [output / "funding.parquet"] if name == "swap_funding" else sorted(
            (output / name).rglob("*.parquet"))
        column = "funding_time" if name == "swap_funding" else "open_time"
        ranges = [check_output_range(path, column, lower, DEVELOPMENT_END) for path in paths]
        starts = [start for _, start, _ in ranges if start is not None]
        ends = [end for _, _, end in ranges if end is not None]
        count = sum(rows for rows, _, _ in ranges)
        expected = coverage[name]["settlements" if name == "swap_funding" else "bars"]
        if count != expected or (name != "swap_funding" and (not starts or min(starts) != lower)):
            raise ValueError(f"unexpected output coverage for {name}")
        result[name] = {"rows": count, "first": iso(min(starts)) if starts else None,
                        "last": iso(max(ends)) if ends else None}
    check_output_range(output / "conflicts.parquet", "open_time",
                       file_window(PRODUCTS["spot_candles"].first)[0], DEVELOPMENT_END)
    return result


def rest_bars(client, inst, start, end):
    results = {}
    while end > start:
        rows = client.candles(inst, end, start - 1)
        if not rows:
            break
        for row in rows:
            stamp = int(row[0])
            if stamp in results:
                raise ValueError(f"duplicate REST candle for {inst} {iso(stamp)}")
            results[stamp] = tuple(Decimal(value) for value in row[1:8])
        end = min(int(row[0]) for row in rows)
    return results


def projected_bars(output, name, inst, start, end):
    result = {}
    months = {utc_date(stamp).strftime("%Y-%m") for stamp in (start, end - 1)}
    for month in sorted(months):
        path = output / name / f"month={month}" / "part.parquet"
        if not path.exists():
            continue
        # Dataset filters skip all row groups outside the sampled day.
        rows = pq.read_table(path, filters=[("inst_id", "=", inst),
                                           ("open_time", ">=", start), ("open_time", "<", end)])
        for row in rows.to_pylist():
            result[row["open_time"]] = tuple(row[field] for field in
                                            ("open", "high", "low", "close", "base_volume", "quote_volume"))
    return result


def compare_day(raw_rows, output, client, name, label, inst):
    start, end = file_window(label)
    kind = PRODUCTS[name].kind
    selected = raw_rows.filter(pc.equal(raw_rows["instrument_name"], inst))
    rows, _, _, _ = remove_duplicates(eligible_rows(selected, kind, label, "open_time"))
    fields = ("open", "high", "low", "close", "vol", "vol_ccy", "vol_quote")
    archive = {row["_stamp"]: tuple(None if row[field] in {"", "None", "NULL", "null"} else Decimal(row[field])
                                   for field in fields)
               for row in rows.select(["_stamp", *fields]).to_pylist()}
    base = fields.index(volume_columns(kind)[0])
    normalized = {stamp: (*values[:4], values[base], values[5] if kind == "SPOT" and values[6] is None
                          else values[6]) for stamp, values in archive.items()}
    projected = projected_bars(output, name, inst, start, end)
    if projected != {stamp: tuple(float(value) if value is not None else None for value in record)
                     for stamp, record in normalized.items()}:
        raise ValueError(f"snapshot projection mismatch for {inst} {label}")
    identity = {"product": name, "label": label.isoformat(), "inst_id": inst, "archive": len(archive),
                "legacy_spot_quote_rows": sum(kind == "SPOT" and values[6] is None and values[5] is not None
                                              for values in archive.values())}
    try:
        rest = rest_bars(client, inst, start, end)
    except DiscoveryError as exc:
        return dict(identity, error=str(exc))
    common = archive.keys() & rest.keys()
    nonzero = [stamp for stamp in common if rest[stamp][6] > 0]
    matches = sum(normalized[stamp] == (*rest[stamp][:4], rest[stamp][base], rest[stamp][6]) for stamp in common)
    return dict(identity, rest=len(rest), common=len(common), exact=matches,
                ohlc=sum(archive[stamp][:4] == rest[stamp][:4] for stamp in common),
                archive_only=len(archive.keys() - rest.keys()), rest_only=len(rest.keys() - archive.keys()),
                nonzero=len(nonzero),
                quote_matches={field: sum(archive[stamp][index] == rest[stamp][6] for stamp in nonzero)
                               for index, field in enumerate(fields[4:], start=4)},
                base_matches={field: sum(archive[stamp][index] == rest[stamp][base] for stamp in nonzero)
                              for index, field in enumerate(fields[4:], start=4)})


def verify_rest(raw, output, inventory, coverage, evidence):
    client = Discovery(evidence)
    rng = Random(VERIFY_SEED)
    samples = []
    annual = {}
    try:
        for name, counts in SAMPLE_COUNTS.items():
            product = PRODUCTS[name]
            live = {row["instId"] for row in client.instruments(product.kind)
                    if row.get("state") == "live" and in_universe(row)}
            annual[name] = {year: {"ids": len(ids), "not_live": len(set(ids) - live)}
                            for year, ids in coverage[name]["yearly_instrument_ids"].items()}
            for year, count in zip(range(product.first.year, LAST_LABEL.year + 1), counts, strict=True):
                files = inventory[name]["files"]
                days = sorted(date.fromisoformat(key) for key in files if key.startswith(str(year)))
                rng.shuffle(days)
                selected_days = 0
                for label in days:
                    item = files[label.isoformat()]
                    rows = read_bundle(raw / name / item["filename"])
                    # Current listTime can postdate archived bars under the same ID.
                    eligible = sorted(set(pc.unique(rows["instrument_name"]).to_pylist()) & live)
                    if not eligible:
                        continue
                    inst = rng.choice(eligible)
                    result = compare_day(rows, output, client, name, label, inst)
                    samples.append(result)
                    selected_days += 1
                    print(f"REST sample {len(samples)}/20: {inst} {label}", flush=True)
                    if selected_days == count:
                        break
                if selected_days != count:
                    raise ValueError(f"too few REST comparison candidates for {name} {year}")
    finally:
        write_json(evidence / "requests.json", client.attempts)
    return annual, samples


def slot_ranges(stamps):
    spans = []
    for stamp in sorted(stamps):
        if spans and stamp == spans[-1][1] + FUNDING_INTERVAL:
            spans[-1][1] = stamp
        else:
            spans.append([stamp, stamp])
    return [[iso(first), iso(last), (last - first) // FUNDING_INTERVAL + 1] for first, last in spans]


def match_funding_slots(expected, observed):
    """Assign at most one settlement to each nominal slot within OKX's one-minute assessment window."""
    matched = {}
    for stamp in sorted(observed):
        slot = stamp // FUNDING_INTERVAL * FUNDING_INTERVAL
        if slot in expected and stamp - slot <= MINUTE_MS:
            matched.setdefault(slot, stamp)
    return matched


def funding_coverage(output):
    roster = pq.read_table(output / "roster.parquet", filters=[("product", "=", "swap_candles")])
    bounds = {row["inst_id"]: (row["first_open_time"], row["last_open_time"]) for row in roster.to_pylist()}
    funding = pq.read_table(output / "funding.parquet", columns=["inst_id", "funding_time"])
    result = {}
    for inst in FUNDING_SWAPS:
        first, last = bounds[inst]
        first_slot = -(-first // FUNDING_INTERVAL) * FUNDING_INTERVAL
        expected = set(range(first_slot, last + MINUTE_MS, FUNDING_INTERVAL))
        observed = set(funding.filter(pc.equal(funding["inst_id"], inst))["funding_time"].to_pylist())
        matched = match_funding_slots(expected, observed)
        missing, outside = expected - matched.keys(), observed.difference(matched.values())
        to_month = lambda ms: utc_date(ms).strftime("%Y-%m")
        expected_counts = Counter(map(to_month, expected))
        observed_counts = Counter(map(to_month, observed))
        matched_counts = Counter(map(to_month, matched))
        months = sorted(expected_counts.keys() | observed_counts.keys())
        result[inst] = {
            "months": {month: {"expected": expected_counts[month], "present": observed_counts[month],
                               "matched_slots": matched_counts[month]} for month in months},
            "missing_nominal_slots": slot_ranges(missing),
            "outside_matched_slots": list(map(iso, sorted(outside))),
        }
    return result


def describe_report(report, result, coverage):
    lines = ["# Stage 0 verification", "",
             f"Snapshot manifest SHA-256 `{result['manifest_sha256']}`.",
             f"Replay manifest SHA-256 `{result['replay_sha256']}`.",
             f"Verified {result['raw_files']:,} raw ZIP hashes and {result['replay_files']:,} replay output hashes.",
             f"The snapshot occupies {result['output_bytes']:,} bytes.", "",
             "## Bounds and candle quality", "",
             "| Product | Rows | Earliest UTC | Latest UTC | Exact extra duplicates | Conflicting minutes | Distinct conflicting rows | Short days / instrument-days |",
             "| --- | ---: | --- | --- | ---: | ---: | ---: | ---: |"]
    for name, ranges in result["ranges"].items():
        qa = coverage[name]
        short = (f"{qa.get('short_instrument_days', 0):,} / {qa['instrument_days']:,}"
                 if "instrument_days" in qa else "n/a")
        lines.append(f"| {name} | {ranges['rows']:,} | {ranges['first']} | {ranges['last']} | "
                     f"{qa.get('exact_duplicate_rows', 0):,} | {qa.get('conflict_minutes', 0):,} | "
                     f"{qa.get('conflicting_distinct_rows', 0):,} | {short} |")
    for name in SAMPLE_COUNTS:
        stats = coverage[name]
        worst = ", ".join(f"{row['inst_id']} {row['label']} ({row['bars']:,})"
                          for row in stats["worst_instrument_days"][:5])
        lines.extend(["", f"Worst {name} days by rows remaining: {worst or 'none'}."])
        lines.append(f"Missing base volume on {stats.get('null_base_volume', 0):,} rows and missing quote "
                     f"volume on {stats.get('null_quote_volume', 0):,} rows. "
                     f"Legacy spot quote fallback used on {stats.get('legacy_spot_quote_rows', 0):,} rows.")
    lines.extend(["", "## Point-in-time universe", "",
                  "| Product | UTC year | Eligible IDs | Absent from current live inventory |",
                  "| --- | ---: | ---: | ---: |"])
    for name, years in result["annual"].items():
        for year, counts in years.items():
            lines.append(f"| {name} | {year} | {counts['ids']:,} | {counts['not_live']:,} |")
    lines.extend(["", "## REST sample", "",
                  f"Seed {VERIFY_SEED}. Dates were shuffled by calendar file year before sampling one instrument "
                  "with an exact archived ID in the current live inventory per selected date. The open time and amount comparison "
                  "uses exact decimals from the original source fields. Parquet projections were checked as float64.",
                  "", "| Product | UTC+8 file label | Instrument | Archive rows | REST rows | Shared minutes | Exact OHLC and both volumes |",
                  "| --- | --- | --- | ---: | ---: | ---: | ---: |"])
    for sample in result["rest"]:
        lines.append(f"| {sample['product']} | {sample['label']} | {sample['inst_id']} | {sample['archive']} | "
                     f"{sample.get('rest', 'error')} | {sample.get('common', '-')} | {sample.get('exact', '-')} |")
    for name in SAMPLE_COUNTS:
        samples = [sample for sample in result["rest"] if sample["product"] == name and "error" not in sample]
        base, quote = Counter(), Counter()
        for sample in samples:
            base.update(sample["base_matches"])
            quote.update(sample["quote_matches"])
        count = sum(sample["nonzero"] for sample in samples)
        lines.extend(["", f"On {count:,} shared nonzero REST-volume {name} minutes, exact candidate matches against "
                     f"REST base volume were {dict(base)}. Exact matches against REST quote volume were {dict(quote)}."])
    for sample in result["rest"]:
        if "error" in sample:
            lines.extend(["", f"REST request error for {sample['inst_id']} {sample['label']}: {sample['error']}."])
    lines.extend(["", "The snapshot uses `vol_quote` for quote volume and falls back to `vol_ccy` when legacy "
                  "spot exports omit it. It uses `vol` for spot base volume and `vol_ccy` for swap base volume. "
                  "[OKX candle field definitions](https://www.okx.com/docs-v5/en/#order-book-trading-market-data-get-candlesticks-history)",
                  "", "## Funding", "",
                  "Cells give present / nominal scheduled settlements. Expected slots use the 00:00, 08:00 and 16:00 UTC "
                  "cadence during the observed candle life inside development. Each slot accepts one assessment within "
                  "60 seconds after its scheduled time. The original archive timestamps are retained. "
                  "Historical per-instrument schedule changes were not independently reconstructed. "
                  "[OKX funding schedule](https://www.okx.com/help/perps-funding-fee-mechanism)",
                  "", "| UTC month | " + " | ".join(FUNDING_SWAPS) + " |",
                  "| --- | ---: | ---: | ---: | ---: |"])
    months = sorted({month for stats in result["funding"].values() for month in stats["months"]})
    for month in months:
        cells = [stat["months"].get(month, {"present": 0, "expected": 0}) for stat in result["funding"].values()]
        lines.append(f"| {month} | " + " | ".join(f"{v['present']} / {v['expected']}" for v in cells) + " |")
    for inst, stats in result["funding"].items():
        lines.extend(["", f"### {inst}", ""])
        for first, last, count in stats["missing_nominal_slots"]:
            lines.append(f"- Missing nominal UTC slots {first} to {last} ({count}).")
        for stamp in stats["outside_matched_slots"]:
            lines.append(f"- Settlement outside the matched assessment windows at {stamp} UTC.")
        if not (stats["missing_nominal_slots"] or stats["outside_matched_slots"]):
            lines.append("All observed funding times agree with the nominal schedule.")
    lines.extend(["", "## Missing input files", ""])
    for name, stats in coverage.items():
        missing = ", ".join(stats["missing_catalog"]) or "none"
        unavailable = ", ".join(stats["unavailable_cdn"]) or "none"
        lines.append(f"- {name} catalog missing labels: {missing}. CDN missing labels: {unavailable}.")
    lines.extend(["", "Full request evidence, including per-sample mismatch counts, is under ignored "
                  "`data/verification/stage-0/`. Replay used the pinned raw ZIPs without network calls.", ""])
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_bytes("\n".join(lines).encode("utf-8"))


def verify(raw: Path, output: Path, replay: Path, evidence: Path, report: Path):
    inventory = raw_inventory(raw)
    count = verify_raw(raw, inventory)
    print(f"Verified {count} raw ZIP hashes", flush=True)
    manifest = read_json(output / "manifest.json")
    if manifest != snapshot_manifest(output, raw / RAW_MANIFEST):
        raise ValueError("snapshot does not match the pinned manifest")
    coverage = read_json(output / "coverage.json")
    ranges = verify_ranges(output, coverage)
    annual, samples = verify_rest(raw, output, inventory, coverage, evidence)
    funding = funding_coverage(output)
    result = {
        "raw_files": count,
        "manifest_sha256": sha256(output / "manifest.json"),
        "output_bytes": sum(item["bytes"] for item in manifest["files"].values())
        + (output / "manifest.json").stat().st_size,
        "ranges": ranges, "annual": annual, "rest_seed": VERIFY_SEED, "rest": samples, "funding": funding,
    }
    write_json(evidence / "checks-before-replay.json", result)
    exact = sum(sample.get("exact", 0) for sample in samples)
    shared = sum(sample.get("common", 0) for sample in samples)
    print(f"REST matched {exact:,}/{shared:,} shared minutes across {len(samples)} samples", flush=True)
    if not replay.exists():
        try:
            build(raw, replay)
        except FileExistsError:
            # A separate replay worker may have published while we waited for its lock.
            if not (replay / "manifest.json").is_file():
                raise
    replay_sha = sha256(replay / "manifest.json")
    if snapshot_manifest(replay, raw / RAW_MANIFEST) != manifest or replay_sha != result["manifest_sha256"]:
        raise ValueError("offline replay did not match")
    result.update(replay_files=len(manifest["files"]) + 1, replay_sha256=replay_sha)
    write_json(evidence / "result.json", result)
    describe_report(report, result, coverage)
    print(f"Replay matched {result['replay_files']} files", flush=True)
