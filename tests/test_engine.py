from datetime import UTC, datetime

import numpy as np
import pytest

from okx_pump.bars import BarSeries, fill_gaps
from okx_pump.signal import baseline_windows, emit_signals
from okx_pump.trades import slippage, trade_net, funding_credit, execute
from okx_pump.metrics import bootstrap_lower, max_concurrency, concentration, score_events
from okx_pump.selection import choose_cell, gate_failures


def series(times, closes, volumes):
    a = np.asarray(closes, dtype=float)
    return BarSeries("X-USDT", np.asarray(times, dtype=np.int64), a, a, a, a,
                     np.asarray(volumes, dtype=float), np.zeros(len(a), dtype=bool))


def test_fill_five_and_break_six():
    minute = 60_000
    short = fill_gaps(series([0, 6 * minute], [1, 2], [3, 4]))
    assert len(short.times) == 7
    assert short.volume.tolist() == [3, 0, 0, 0, 0, 0, 4]
    assert not short.broken.any()
    long = fill_gaps(series([0, 7 * minute], [1, 2], [3, 4]))
    assert len(long.times) == 2 and long.broken.tolist() == [False, True]


def test_baseline_skips_broken_window_and_none_left():
    s = series(np.arange(7) * 60_000, [1] * 7, [1, 1, 1, 1, 1, 10, 10])
    s.broken[3] = True
    base = baseline_windows(s.volume, s.broken, 2, history=4)
    assert base[6] == 2  # Prior valid window ends at 2; window ending 4 crosses break.
    assert np.isnan(base[2])


def test_baseline_uses_exact_time_alignment_after_long_gap():
    stamps = np.array([0, 1, 2, 3, 11, 12, 13, 14, 15])*60_000
    s = series(stamps, [1]*len(stamps), [1, 1, 1, 10, 1, 1, 1, 1, 1])
    s.broken[4] = True
    base = baseline_windows(s.volume, s.broken, 2, history=12, times=s.times)
    assert base[-1] == 6.5  # Exact prior ends at minute 13 and minute 3.


def test_signal_threshold_surge_and_cooldown():
    s = series(np.arange(6) * 60_000, [100, 100, 106, 106, 112, 112], [1, 1, 10, 10, 10, 10])
    eligible = np.ones(6, dtype=bool)
    assert emit_signals(s, eligible, 1, .05, baseline=np.array([np.nan, 1, 1, 1, 1, 1]), cooldown=2).tolist() == [2, 4]
    assert emit_signals(s, eligible, 1, .07, baseline=np.array([np.nan, 1, 1, 1, 1, 1]), cooldown=2).tolist() == []
    assert emit_signals(s, eligible, 1, .05, baseline=np.array([np.nan, 3, 3, 3, 3, 3]), cooldown=2).tolist() == []
    closes = np.ones(150)*100
    for index in (10, 50, 140):
        closes[index:] *= 1.06
    volumes = np.ones(150)
    volumes[[10, 50, 140]] = 10
    long_series = series(np.arange(150)*60_000, closes, volumes)
    assert emit_signals(long_series, np.ones(150, dtype=bool), 1, .05,
                        baseline=np.ones(150), cooldown=120).tolist() == [10, 140]


def test_slippage_fees_and_funding():
    assert slippage(100, 100, 100) == .001
    assert slippage(102, 98, 100) == .01
    long = trade_net(100, 110, .001, .001, "long", "spot")
    short = trade_net(100, 90, .001, .001, "short", "swap", funding=.002)
    assert long == pytest.approx(110 * .999 / (100 * 1.001) - 1 - .002)
    assert short == pytest.approx(1 - (90 * 1.001) / (100 * .999) - .001 + .002)
    slot = 8 * 3_600_000
    assert funding_credit(0, slot, np.array([slot]), np.array([.003]), "short") == .003
    assert funding_credit(slot, slot + 60_000, np.array([slot]), np.array([.003]), "short") == 0
    assert funding_credit(0, slot, np.array([], dtype=np.int64), np.array([]), "short") is None
    assert funding_credit(0, slot + 60_000, np.array([slot + 60_000]), np.array([.004]), "short") == .004
    assert funding_credit(0, slot + 180_000, np.array([slot + 120_000]), np.array([.004]), "short") is None
    assert funding_credit(slot + 60_000, slot + 180_000,
                          np.array([slot + 120_000]), np.array([.004]), "short") == .004


def test_forced_exit_after_broken_gap():
    s = series([0, 60_000, 120_000, 10*60_000], [100, 100, 100, 90], [1]*4)
    s.broken[3] = True
    event, reason = execute(s, 0, H=5, direction="long", venue="spot", end=20*60_000)
    assert reason is None and event["exit_time"] == 11*60_000


def test_bootstrap_concurrency_concentration():
    nets = np.array([1., 2., -1., 3.])
    days = np.array([0, 0, 1, 2])
    rng = np.random.default_rng(20261215)
    manual = []
    for _ in range(4):
        draws = rng.integers(0, 3, size=3)
        values = np.concatenate([nets[days == day] for day in draws])
        manual.append(values.mean())
    assert bootstrap_lower(nets, days, samples=4) == np.percentile(manual, 2.5, method="linear")
    assert max_concurrency([(0, 10), (10, 20), (5, 15)]) == 2
    assert concentration(["A", "A", "B"], [1., 2., 1.]) == .75


def test_metric_audit_bases_and_years():
    events = [{"inst_id": "A-USDT", "signal_time": 1_000, "entry_time": 2_000,
               "exit_time": 3_000, "net": .1},
              {"inst_id": "A-USDT", "signal_time": 2_000, "entry_time": 3_000,
               "exit_time": 4_000, "net": .2},
              {"inst_id": "B-USDT", "signal_time": 86_400_000+1_000, "entry_time": 86_400_000+2_000,
               "exit_time": 86_400_000+3_000, "net": .1}]
    result = score_events(events)
    assert result["top_base"] == "A"
    assert result["top5_bases"][0]["events"] == 2
    assert result["top5_bases"][0]["net"] == pytest.approx(.3)
    assert result["yearly"]["1970"]["events"] == 3


def test_selection_and_each_gate():
    cell = {"n": 200, "mean": .01, "lower": .001, "beats": 951, "total": 2,
            "concentration": .25, "half_means": [.01, .02], "theta": .05, "L": 5,
            "H": 15, "direction": "continuation"}
    assert not gate_failures(cell)
    changes = [("n", 199), ("mean", 0), ("lower", 0), ("beats", 950),
               ("concentration", .26), ("half_means", [.01, 0])]
    for index, (key, value) in enumerate(changes, 1):
        assert gate_failures(dict(cell, **{key: value})) == [f"G{index}"]
    assert choose_cell([cell, dict(cell, theta=.10)])["theta"] == .05
    for field, worse in (("lower", 0), ("mean", 0), ("theta", .10), ("L", 15), ("H", 60),
                         ("direction", "fade")):
        assert choose_cell([cell, dict(cell, **{field: worse})]) is cell


def test_holdout_refusal():
    from okx_pump.bars import assert_development
    with pytest.raises(ValueError):
        assert_development(np.array([int(datetime(2023, 6, 1, tzinfo=UTC).timestamp() * 1000)]))
