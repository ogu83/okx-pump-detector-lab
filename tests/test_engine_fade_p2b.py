from datetime import UTC, datetime

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from okx_pump.evaluate import run
from okx_pump.eligibility import eligible_swap
from okx_pump.loader import load_snapshot


def stamp(day, hour, minute=0):
    return int(datetime(2023, 5, day, hour, minute, tzinfo=UTC).timestamp()*1000)


def test_fade_end_to_end_late_missing_and_no_pair(tmp_path):
    start, last = stamp(19, 0), stamp(27, 18)
    times = np.arange(start, last, 60_000, dtype=np.int64)
    first, no_pair, second = stamp(27, 7, 56), stamp(27, 12), stamp(27, 15, 56)
    spot_times = times[(times < no_pair) | (times >= no_pair+6*60_000)]
    spot = pa.table({"inst_id": ["X-USDT"]*len(spot_times), "open_time": spot_times,
                     "open": np.ones(len(spot_times)), "high": np.ones(len(spot_times)),
                     "low": np.ones(len(spot_times)), "close": np.ones(len(spot_times)),
                     "quote_volume": np.full(len(spot_times), 20_000.)})
    close = np.ones(len(times))*100
    close[times >= first] *= 1.06
    close[times >= no_pair] *= 1.06
    close[times >= second] *= 1.06
    contracts = np.ones(len(times))*1000
    contracts[np.isin(times, [first, no_pair, second])] = 30_000
    swap = pa.table({"inst_id": ["X-USDT-SWAP"]*len(times), "open_time": times,
                     "open": close, "high": close, "low": close, "close": close,
                     "contracts": contracts})
    for name, table in (("spot_candles", spot), ("swap_candles", swap)):
        target = tmp_path/name/"month=2023-05"
        target.mkdir(parents=True)
        pq.write_table(table, target/"part.parquet")
    pq.write_table(pa.table({"swap_id": ["X-USDT-SWAP"]*2,
                             "start": [start, no_pair+6*60_000], "end": [no_pair, last],
                             "spot_id": ["X-USDT"]*2}), tmp_path/"spot_pair.parquet")
    pq.write_table(pa.table({"inst_id": ["X-USDT-SWAP"],
                             "funding_time": [stamp(27, 8)+11_000],
                             "funding_rate": [.001]}), tmp_path/"funding.parquet")
    report = run(tmp_path, tmp_path/"out", seeds=range(2))
    products, pair_rows, _ = load_snapshot(tmp_path)
    swap_series = products["swap_candles"]["X-USDT-SWAP"]
    pair_intervals = [(row["swap_id"], row["start"], row["end"], row["spot_id"])
                      for row in pair_rows]
    eligible = eligible_swap(swap_series, products["spot_candles"], pair_intervals, 5, 1000)
    assert not eligible[np.searchsorted(swap_series.times, no_pair)]
    cell = next(row for row in report["cells"] if row["direction"] == "fade" and
                row["L"] == 5 and row["theta"] == .05 and row["H"] == 15)
    expected = 1 - 1.001/.999 - .001 + .001
    assert cell["n"] == 1
    assert cell["dropped"]["funding_gap"] == 1
    assert cell["mean"] == pytest.approx(expected, abs=1e-12)
