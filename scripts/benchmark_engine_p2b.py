"""Realistic synthetic load for P2b; never reads market snapshots."""

import json
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from okx_pump.evaluate import run

ROOT = Path("data/synthetic/p2b-month")
COUNT = 43_000
SPOTS, SWAPS = 500, 150
START = int(datetime(2023, 5, 1, tzinfo=UTC).timestamp()*1000)
MINUTE = 60_000


def intervals(present, inst, spot):
    edges = np.diff(np.r_[False, present, False].astype(np.int8))
    return [{"swap_id": inst, "start": int(START+a*MINUTE),
             "end": int(START+b*MINUTE), "spot_id": spot}
            for a, b in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1))]


def create():
    rng = np.random.default_rng(20261216)
    stamps = START+np.arange(COUNT, dtype=np.int64)*MINUTE
    presence = {}
    gaps = 0
    pairs = []
    for kind, amount, field in (("spot_candles", SPOTS, "quote_volume"),
                                ("swap_candles", SWAPS, "contracts")):
        path = ROOT/kind/"month=2023-05"/"part.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        schema = pa.schema([("inst_id", pa.string()), ("open_time", pa.int64())] +
                           [(key, pa.float64()) for key in ("open", "high", "low", "close", field)])
        with pq.ParquetWriter(path, schema, compression="zstd", compression_level=1) as writer:
            for i in range(amount):
                inst = f"S{i:04}-USDT" + ("-SWAP" if kind == "swap_candles" else "")
                mask = np.ones(COUNT, dtype=bool)
                if rng.random() < .30:
                    day = int(rng.integers(1, 29))
                    first = day*1440+int(rng.integers(100, 1300))
                    length = 2 if rng.random() < .5 else 8
                    mask[first:first+length] = False
                    gaps += 1
                presence[inst] = mask
                close = 100*np.exp(np.cumsum(rng.normal(0, .0001, COUNT)))
                surges = (4 if kind == "spot_candles" else (14 if i < 50 else 13))
                spike_indices = np.linspace(12_000, 39_000, surges, dtype=int)+i%17
                for at in spike_indices:
                    close[at:] *= 1.06
                high, low = close*1.0002, close*.9998
                volume = np.full(COUNT, 20_000. if kind == "spot_candles" else 1_000.)
                volume[spike_indices] *= 30
                table = pa.Table.from_arrays([pa.array([inst]*int(mask.sum())), pa.array(stamps[mask]),
                                              pa.array(close[mask]), pa.array(high[mask]),
                                              pa.array(low[mask]), pa.array(close[mask]),
                                              pa.array(volume[mask])], schema=schema)
                writer.write_table(table)
                if kind == "swap_candles":
                    spot_id = f"S{i:04}-USDT"
                    pairs.extend(intervals(mask & presence[spot_id], inst, spot_id))
    pq.write_table(pa.Table.from_pylist(pairs), ROOT/"spot_pair.parquet")
    slot_times = np.arange(START, START+COUNT*MINUTE, 8*3_600_000, dtype=np.int64)
    funding = [{"inst_id": f"S{i:04}-USDT-SWAP", "funding_time": int(slot+rng.integers(0, 30_001)),
                "funding_rate": 0.} for i in range(SWAPS) for slot in slot_times]
    pq.write_table(pa.Table.from_pylist(funding), ROOT/"funding.parquet")
    return gaps


def main():
    start = time.perf_counter()
    gaps = create() if not (ROOT/"spot_pair.parquet").exists() else None
    creation = time.perf_counter()-start
    stages = defaultdict(float)
    start = time.perf_counter()
    report = run(ROOT, ROOT/"out", n_usdt=1000, timings=stages)
    elapsed = time.perf_counter()-start
    projected = stages["load"]*3*41
    for key, seconds in stages.items():
        if key.endswith("_spot"):
            projected += seconds*41
        elif key.endswith("_swap"):
            projected += seconds*21
    result = {"spot_ids": SPOTS, "swap_ids": SWAPS, "minutes_per_id": COUNT,
              "injected_spot_surges": 2_000, "injected_swap_surges": 2_000,
              "gapped_instrument_days": gaps, "funding_lateness_seconds": "0..30",
              "creation_seconds": creation, "full_pipeline_seconds": elapsed,
              "stages_seconds": dict(stages), "p3_projection_seconds": projected,
              "events_by_cell": [cell["n"] for cell in report["cells"]]}
    (ROOT/"timing.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
