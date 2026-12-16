import numpy as np

from okx_pump.bars import BarSeries
from okx_pump.eligibility import eligible_spot, eligible_swap
from okx_pump.baseline import BaselineAccumulator, valid_random_minutes, baseline_scores


def series(inst, volume, n=11):
    t = np.arange(n, dtype=np.int64)*60_000
    x = np.ones(n)
    return BarSeries(inst, t, x, x, x, x, np.full(n, volume, dtype=float),
                     np.zeros(n, dtype=bool))


def test_swap_uses_spot_quote_and_requires_pair():
    swap = series("X-USDT-SWAP", 100)
    spot = series("X-USDT", 100)
    pairs = [(swap.inst_id, 0, 11*60_000, spot.inst_id)]
    eligible = eligible_swap(swap, {spot.inst_id: spot}, pairs, L=2, n_usdt=1,
                             history=2, day=4, recent=2)
    assert eligible[3]
    assert not eligible_swap(swap, {spot.inst_id: spot}, [], 2, 1,
                             history=2, day=4, recent=2).any()
    assert not eligible_swap(swap, {spot.inst_id: series("X-USDT", 1)}, pairs, 2, 1,
                             history=2, day=4, recent=2).any()


def test_random_candidates_exclude_signal_neighborhood():
    t = np.arange(400, dtype=np.int64)*60_000
    eligible = np.ones(400, dtype=bool)
    candidates = valid_random_minutes(t, eligible, 200, np.array([200*60_000]), H=15,
                                      start=0, end=400*60_000, radius=180, exclusion=120)
    assert 80 in candidates and 200 not in candidates and 320 in candidates
    assert 81 not in candidates and 319 not in candidates


def test_seed_scores_draw_order_and_drops():
    candidates = [np.array([.1, -.2]), np.array([], dtype=float)]
    result = baseline_scores(candidates, seeds=[123])
    rng = np.random.default_rng(123)
    expected = candidates[0][rng.integers(0, 2)]
    assert result[0]["mean"] == expected
    assert result[0]["dropped"] == 1
    streaming = BaselineAccumulator(seeds=[123])
    streaming.consume(candidates[:1])
    streaming.consume(candidates[1:])
    assert streaming.scores() == result
