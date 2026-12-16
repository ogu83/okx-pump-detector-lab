from datetime import date

import pyarrow as pa
import pytest
import numpy as np

from okx_pump.market_data_archives import file_window
from okx_pump.market_data_build import CANDLE_FIELDS
from okx_pump import market_data_build
from okx_pump.market_data_v2 import clean_v2, grouped_times, pair_intervals, pair_month


def candle(inst, stamp, vol="5"):
    return [inst, "1", "2", "1", "3", vol, "None", "None", str(stamp), "1"]


def test_v2_typical_price_and_contracts():
    label = date(2021, 9, 1)
    start, _ = file_window(label)
    for kind, inst, field in (("SPOT", "BTC-USDT", "quote_volume"),
                              ("SWAP", "BTC-USDT-SWAP", "contracts")):
        source = pa.table(dict(zip(CANDLE_FIELDS, zip(*[candle(inst, start)]))))
        row = clean_v2(source, kind, label).bars.to_pylist()[0]
        assert row[field] == (10 if kind == "SPOT" else 5)


def test_pair_intervals_presence_ambiguity_gap_and_old_swap():
    swap = {"X-USDT-SWAP#OLD#9": [0, 60_000, 120_000, 180_000, 240_000]}
    spot = {"X-USDT": [0, 60_000, 180_000, 240_000], "X-USDT#OLD#8": [60_000]}
    intervals, counts = pair_intervals(swap, spot)
    assert intervals == [("X-USDT-SWAP#OLD#9", 0, 60_000, "X-USDT"),
                         ("X-USDT-SWAP#OLD#9", 180_000, 300_000, "X-USDT")]
    assert counts == {"zero": 1, "several": 1}


def test_pair_month_matches_fixture():
    swaps = {"X-USDT-SWAP#OLD#9": np.array([0, 60_000, 120_000, 180_000, 240_000])}
    spots = {"X-USDT": np.array([0, 60_000, 180_000, 240_000]),
             "X-USDT#OLD#8": np.array([60_000])}
    intervals, counts, by_id = pair_month(swaps, spots)
    assert intervals == [("X-USDT-SWAP#OLD#9", 0, 60_000, "X-USDT"),
                         ("X-USDT-SWAP#OLD#9", 180_000, 300_000, "X-USDT")]
    assert counts == {"zero": 1, "several": 1}
    assert by_id["X-USDT-SWAP#OLD#9"]["paired"] == 3


def test_v2_output_guard(monkeypatch):
    label = date(2021, 9, 1)
    start, _ = file_window(label)
    source = pa.table(dict(zip(CANDLE_FIELDS, zip(*[candle("BTC-USDT", start)]))))
    monkeypatch.setattr("okx_pump.market_data_v2.assert_before_holdout",
                        lambda _: (_ for _ in ()).throw(ValueError("sealed holdout")))
    with pytest.raises(ValueError, match="sealed holdout"):
        clean_v2(source, "SPOT", label)


def test_grouped_times_arrow_chunks():
    table = pa.concat_tables([pa.table({"inst_id": ["X", "Y"], "open_time": [0, 60_000]}),
                              pa.table({"inst_id": ["X"], "open_time": [120_000]})])
    grouped = grouped_times(table)
    assert grouped["X"].tolist() == [0, 120_000]
    assert grouped["Y"].tolist() == [60_000]


def test_bounded_prefetch_keeps_archive_order(monkeypatch, tmp_path):
    monkeypatch.setattr(market_data_build, "read_bundle", lambda path: path.name)
    items = [(f"2021-09-0{i}", {"filename": f"{i}.zip"}) for i in (1, 2, 3)]
    rows = list(market_data_build.loaded_days(tmp_path, "spot_candles", items,
                                              lambda source, kind, label: source, workers=2))
    assert [row[2] for row in rows] == ["1.zip", "2.zip", "3.zip"]
