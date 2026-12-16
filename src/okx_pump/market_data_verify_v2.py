"""Verify A3 snapshot, bounded REST samples and offline replay."""

import time
from collections import defaultdict
from datetime import UTC, date, datetime
from pathlib import Path
from random import Random

import numpy as np
import pyarrow.compute as pc
import pyarrow.parquet as pq
import requests

from .guard import assert_before_holdout
from .market_data_archives import RAW_MANIFEST, file_window, read_json, sha256, write_json
from .market_data_build import snapshot_manifest
from .market_data_build_v2 import build_v2


def rest_sample(session, output, product, inst, label):
    start, _ = file_window(date.fromisoformat(label))
    after = start + 1300 * 60_000
    before = after - 101 * 60_000
    assert_before_holdout(after)
    response = session.get("https://www.okx.com/api/v5/market/history-candles",
                           params={"instId": inst, "bar": "1m", "after": str(after),
                                   "before": str(before), "limit": "100"}, timeout=30)
    response.raise_for_status()
    payload = response.json()
    if payload.get("code") != "0":
        raise ValueError(payload.get("msg"))
    rows = {int(row[0]): row for row in payload["data"]}
    if any(not before < stamp < after for stamp in rows):
        raise ValueError("REST sample outside bounded window")
    month = date.fromisoformat(label).strftime("%Y-%m")
    paths = [output / product / f"month={month}" / "part.parquet"]
    # A UTC+8 label may start in the prior UTC month.
    prior = datetime.fromtimestamp(start / 1000, UTC).strftime("%Y-%m")
    if prior != month:
        paths.append(output / product / f"month={prior}" / "part.parquet")
    archive = {}
    for path in paths:
        if path.exists():
            for row in pq.read_table(path, filters=[("inst_id", "=", inst),
                                                    ("open_time", ">", before),
                                                    ("open_time", "<", after)]).to_pylist():
                archive[row["open_time"]] = row
    common = sorted(rows.keys() & archive.keys())
    ohlc = sum(all(archive[t][key] == float(rows[t][index]) for index, key in enumerate(
        ("open", "high", "low", "close"), 1)) for t in common)
    result = {"product": product, "inst_id": inst, "label": label,
              "shared": len(common), "ohlc_float_equal": ohlc}
    if product == "spot_candles":
        errors = [abs(archive[t]["quote_volume"] / float(rows[t][7]) - 1)
                  for t in common if float(rows[t][7]) > 0]
        result.update(nonzero=len(errors), median=float(np.median(errors)) if errors else None,
                      p99=float(np.percentile(errors, 99)) if errors else None)
    else:
        result["contracts_equal"] = sum(archive[t]["contracts"] == float(rows[t][5]) for t in common)
    return result


def verify_v2(raw: Path, previous: Path, output: Path, replay: Path, evidence: Path):
    manifest = read_json(output / "manifest.json")
    if manifest != snapshot_manifest(output, raw / RAW_MANIFEST):
        raise ValueError("v2 manifest mismatch")
    coverage = read_json(output / "coverage.json")
    nulls = {}
    yearly = defaultdict(float)
    for product, column in (("spot_candles", "quote_volume"), ("swap_candles", "contracts")):
        nulls[product] = 0
        for path in sorted((output / product).rglob("part.parquet")):
            table = pq.read_table(path, columns=[column])
            nulls[product] += table[column].null_count
            if product == "spot_candles":
                yearly[path.parent.name[6:10]] += pc.sum(table[column]).as_py() or 0
    previous_samples = read_json(Path("data/verification/stage-0/result.json"))["rest"]
    spot = [row for row in previous_samples if row["product"] == "spot_candles"
            and "error" not in row and row.get("common", 0) > 0]
    # Two P1 2020 candidates had no historical REST bars. Replace them with
    # seeded, continuously listed majors on the same development day.
    extras = [{"inst_id": inst, "label": "2020-12-30", "product": "spot_candles"}
              for inst in ("BTC-USDT", "ETH-USDT", "LTC-USDT", "DOGE-USDT")]
    Random(20261216).shuffle(extras)
    spot += extras[:10 - len(spot)]
    if len(spot) != 10:
        raise ValueError("expected ten spot REST samples")
    swaps = read_json(Path("data/verification/stage-0-v2/ctval-rest.json"))["samples"]
    Random(20261216).shuffle(swaps)
    samples = []
    session = requests.Session()
    session.headers.update({"User-Agent": "ResearchDataClient/1.0"})
    for row in spot[:10] + swaps[:5]:
        product = row.get("product", "swap_candles")
        samples.append(rest_sample(session, output, product, row["inst_id"], row["label"]))
        print(f"REST {len(samples)}/15 {row['inst_id']}", flush=True)
        time.sleep(0.35)
    if not replay.exists():
        build_v2(raw, previous, replay)
    replay_manifest = read_json(replay / "manifest.json")
    if replay_manifest != manifest or sha256(replay / "manifest.json") != sha256(output / "manifest.json"):
        raise ValueError("v2 replay mismatch")
    result = {"manifest_sha256": sha256(output / "manifest.json"),
              "replay_sha256": sha256(replay / "manifest.json"), "files": len(manifest["files"]) + 1,
              "nulls": nulls, "spot_quote_by_year": dict(yearly), "pair": coverage["spot_pair"],
              "rest": samples}
    evidence.mkdir(parents=True, exist_ok=True)
    write_json(evidence / "result.json", result)
    print(f"Verified v2 manifest and {result['files']} replay files", flush=True)
