"""Build the A2/A3 snapshot from pinned raw ZIPs."""

import shutil
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq

from .market_data_archives import PRODUCTS, RAW_MANIFEST, read_json, sha256, write_json
from .market_data_build import (CONFLICT_SCHEMA, candle_days, raw_inventory, snapshot_manifest,
                                writer)
from .market_data_v2 import (PAIR_SCHEMA, SPOT_SCHEMA, SWAP_SCHEMA, clean_v2, grouped_times,
                             pair_month)
from .market_data_verify import verify_raw


def build_v2(raw: Path, previous: Path, destination: Path):
    if destination.exists():
        raise FileExistsError(destination)
    inventory = raw_inventory(raw)
    print(f"Verified {verify_raw(raw, inventory)} raw ZIP hashes", flush=True)
    prior_manifest = read_json(previous / "manifest.json")
    if prior_manifest != snapshot_manifest(previous, raw / RAW_MANIFEST):
        raise ValueError("v1 snapshot differs from manifest")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix=".stage-0-v2-") as temp:
        output = Path(temp) / "snapshot"
        output.mkdir()
        for filename in ("funding.parquet", "roster.parquet", "conflicts.parquet"):
            shutil.copyfile(previous / filename, output / filename)
        coverage = {"swap_funding": read_json(previous / "coverage.json")["swap_funding"]}
        # Conflicts were resolved by the same raw-field rule as v1; copied table is authoritative.
        with writer(output / "discarded-v2-conflicts.parquet", CONFLICT_SCHEMA.append(
                    pa.field("product", pa.string()))) as conflicts:
            for name, schema in (("spot_candles", SPOT_SCHEMA), ("swap_candles", SWAP_SCHEMA)):
                items = sorted(inventory[name]["files"].items())
                _, stats = candle_days(raw, output, name, items, len(items), conflicts,
                                       cleaner=clean_v2, schema=schema, workers=4)
                stats.update(missing_catalog=inventory[name]["missing_catalog"],
                             unavailable_cdn=inventory[name]["unavailable_cdn"])
                coverage[name] = stats
        # The recomputed conflict file must be identical to the copied v1 table.
        if not pq.read_table(output / "discarded-v2-conflicts.parquet").equals(
                pq.read_table(output / "conflicts.parquet")):
            raise ValueError("v2 conflict resolution differs from v1")
        (output / "discarded-v2-conflicts.parquet").unlink()
        pair_counts = Counter()
        by_id = {}
        with writer(output / "spot_pair.parquet", PAIR_SCHEMA) as sink:
            months = sorted(path.parent.name[6:] for path in (output / "swap_candles").rglob("part.parquet"))
            for month in months:
                swap_path = output / "swap_candles" / f"month={month}" / "part.parquet"
                spot_path = output / "spot_candles" / f"month={month}" / "part.parquet"
                swaps = grouped_times(pq.read_table(swap_path, columns=["inst_id", "open_time"]))
                spots = grouped_times(pq.read_table(spot_path, columns=["inst_id", "open_time"])) if spot_path.exists() else {}
                intervals, counts, ids = pair_month(swaps, spots)
                if intervals:
                    sink.write_table(pa.Table.from_pylist([dict(zip(PAIR_SCHEMA.names, row)) for row in intervals],
                                                       schema=PAIR_SCHEMA))
                pair_counts.update(counts)
                for inst, values in ids.items():
                    entry = by_id.setdefault(inst, Counter())
                    entry.update(values)
                print(f"Paired {month}: {len(intervals)} intervals", flush=True)
        coverage["spot_pair"] = {"counts": dict(pair_counts), "by_id": {k: dict(v) for k, v in sorted(by_id.items())}}
        write_json(output / "coverage.json", coverage)
        manifest = snapshot_manifest(output, raw / RAW_MANIFEST)
        write_json(output / "manifest.json", manifest)
        output.rename(destination)
    print(f"Snapshot {destination}: {sha256(destination / 'manifest.json')}", flush=True)
