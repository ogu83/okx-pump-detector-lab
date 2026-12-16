"""Create and time a synthetic month; never reads the real snapshot."""

import json
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from okx_pump.evaluate import run

ROWS = 43_000
SPOTS = 500
SWAPS = 150
START = int(datetime(2023, 5, 1, tzinfo=UTC).timestamp() * 1000)
ROOT = Path("data/synthetic/p2-month")


def make_data():
    rng = np.random.default_rng(20261216)
    stamps = START + np.arange(ROWS, dtype=np.int64)*60_000
    for kind, count, volume_name in (("spot_candles", SPOTS, "quote_volume"),
                                     ("swap_candles", SWAPS, "contracts")):
        target = ROOT/kind/"month=2023-05"/"part.parquet"
        target.parent.mkdir(parents=True, exist_ok=True)
        schema = pa.schema([("inst_id", pa.string()), ("open_time", pa.int64())] +
                           [(name, pa.float64()) for name in ("open", "high", "low", "close", volume_name)])
        with pq.ParquetWriter(target, schema, compression="zstd", compression_level=1) as writer:
            for i in range(count):
                inst = f"S{i:04}-USDT" + ("-SWAP" if kind == "swap_candles" else "")
                close = 100*np.exp(np.cumsum(rng.normal(0, .0001, ROWS)))
                if kind == "spot_candles" and i < 10:
                    close[15_000:] *= 1.11
                high = close*1.0002
                low = close*.9998
                volume = np.full(ROWS, 20_000. if kind == "spot_candles" else 1_000.)
                if kind == "spot_candles" and i < 10:
                    volume[15_000:15_015] *= 10
                table = pa.Table.from_arrays([
                    pa.array([inst]*ROWS), pa.array(stamps), pa.array(close), pa.array(high),
                    pa.array(low), pa.array(close), pa.array(volume)], schema=schema)
                writer.write_table(table)
    pairs = [{"swap_id": f"S{i:04}-USDT-SWAP", "start": int(stamps[0]),
              "end": int(stamps[-1]+60_000), "spot_id": f"S{i:04}-USDT"} for i in range(SWAPS)]
    pq.write_table(pa.Table.from_pylist(pairs), ROOT/"spot_pair.parquet")
    funding = [{"inst_id": f"S{i:04}-USDT-SWAP", "funding_time": int(slot), "funding_rate": 0.}
               for i in range(SWAPS) for slot in range(START, int(stamps[-1])+1, 8*3_600_000)]
    pq.write_table(pa.Table.from_pylist(funding), ROOT/"funding.parquet")


def main():
    began = time.perf_counter()
    if not (ROOT/"spot_pair.parquet").exists():
        make_data()
    created = time.perf_counter() - began
    began = time.perf_counter()
    report = run(ROOT, ROOT/"out", n_usdt=1000)
    evaluated = time.perf_counter() - began
    result = {"spot_ids": SPOTS, "swap_ids": SWAPS, "minutes_per_id": ROWS,
              "baseline_seeds": 1000, "data_creation_seconds": created,
              "full_pipeline_seconds": evaluated, "p3_41_month_projection_seconds": evaluated*41,
              "synthetic_event_counts": [cell["n"] for cell in report["cells"]]}
    (ROOT/"timing.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    main()
