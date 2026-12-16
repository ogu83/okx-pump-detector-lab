from datetime import UTC, datetime

import numpy as np

from okx_pump.bars import BarSeries, fill_gaps
from okx_pump.trades import FUNDING_INTERVAL, execute, trade_arrays


def fixture():
    start = int(datetime(2023, 5, 31, 7, tzinfo=UTC).timestamp()*1000)
    minutes = np.arange(610)
    minutes = minutes[(minutes != 140) & (minutes != 141) & ~((minutes >= 30) & (minutes <= 37))]
    times = start + minutes*60_000
    close = 100 + np.sin(minutes/17)*2
    series = BarSeries("X-USDT-SWAP", times, close, close*1.002, close*.998,
                       close, np.ones(len(times)), np.zeros(len(times), dtype=bool))
    series = fill_gaps(series)
    eight = start + 60*60_000
    sixteen = eight + FUNDING_INTERVAL
    funding_times = np.array([eight+11_000, eight+2*60_000, sixteen+120_000], dtype=np.int64)
    funding_rates = np.array([.001, .0002, -.0003])
    return series, funding_times, funding_rates, start+600*60_000


def test_vectorized_projection_matches_reference_every_minute():
    series, times, rates, end = fixture()
    for venue, direction in (("spot", "long"), ("swap", "short")):
        for H in (15, 60):
            for window_end in (end, None):
                projected = trade_arrays(series, H, direction, venue, times, rates, end=window_end)
                assert len(projected["net"]) == len(series.times)
                for index in range(len(series.times)):
                    event, reason = execute(series, index, H, direction, venue, times, rates, end=window_end)
                    assert projected["reason"][index] == reason
                    if event is not None:
                        assert abs(projected["net"][index] - event["net"]) <= 1e-12


def test_vectorized_gap_fill_matches_reference():
    raw, _, _, _ = fixture()
    # Reconstruct a sparse input with both gap types and compare to the
    # original row-wise definition on all output fields.
    keep = raw.volume != 0
    sparse = BarSeries(raw.inst_id, raw.times[keep], raw.open[keep], raw.high[keep],
                       raw.low[keep], raw.close[keep], raw.volume[keep],
                       np.zeros(int(keep.sum()), dtype=bool))
    series = fill_gaps(sparse)
    expected = []
    for i, stamp in enumerate(sparse.times):
        missing = 0 if i == 0 else (stamp-sparse.times[i-1])//60_000-1
        if 0 < missing <= 5:
            for j in range(int(missing)):
                previous = sparse.close[i-1]
                expected.append((sparse.times[i-1]+(j+1)*60_000, previous, previous,
                                 previous, previous, 0., False))
        expected.append((stamp, sparse.open[i], sparse.high[i], sparse.low[i],
                         sparse.close[i], sparse.volume[i], bool(missing > 5)))
    for actual, column in zip((series.times, series.open, series.high, series.low,
                               series.close, series.volume, series.broken), zip(*expected)):
        np.testing.assert_array_equal(actual, column)
    assert len(series.times) == 602  # 610 original slots minus 8 broken-gap missing minutes.
    assert series.broken.sum() == 1
    # The two-minute short gap is filled with zero-volume previous-close bars.
    short = np.flatnonzero(series.volume == 0)
    assert len(short) == 2
    assert np.all(series.close[short] == series.close[short[0]-1])
