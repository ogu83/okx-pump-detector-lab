from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from okx_pump.loader import load_snapshot
from okx_pump.guard import HOLDOUT_MS


def write_tree(root, stamp):
    for name, volume in (("spot_candles", "quote_volume"), ("swap_candles", "contracts")):
        target = root/name/"month=2023-05"
        target.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.table({"inst_id": ["X-USDT" if name.startswith("spot") else "X-USDT-SWAP"],
                                 "open_time": [stamp], "open": [1.], "high": [1.],
                                 "low": [1.], "close": [1.], volume: [10.]}), target/"part.parquet")
    pq.write_table(pa.table({"swap_id": ["X-USDT-SWAP"], "start": [stamp],
                             "end": [stamp+60_000], "spot_id": ["X-USDT"]}), root/"spot_pair.parquet")
    pq.write_table(pa.table({"inst_id": ["X-USDT-SWAP"], "funding_time": [stamp],
                             "funding_rate": [.001]}), root/"funding.parquet")


def test_synthetic_v2_loader_and_guard(tmp_path):
    stamp = 1_685_481_600_000  # 2023-05-30 UTC
    write_tree(tmp_path, stamp)
    products, pairs, funding = load_snapshot(tmp_path)
    assert products["spot_candles"]["X-USDT"].volume.tolist() == [10.]
    assert pairs[0]["spot_id"] == "X-USDT"
    assert funding[0]["funding_rate"] == .001
    write_tree(tmp_path, HOLDOUT_MS)
    with pytest.raises(ValueError, match="holdout"):
        load_snapshot(tmp_path)
