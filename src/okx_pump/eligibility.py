"""Point-in-time spot and swap liquidity filters (A3, C1, C3)."""

import numpy as np

from .bars import MINUTE, valid_window


def eligible_spot(series, L, n_usdt, history=10_080, day=1440, recent=60):
    count = len(series.times)
    result = np.zeros(count, dtype=bool)
    if not count:
        return result
    t = series.times
    prefix = np.r_[0., np.cumsum(series.volume)]
    left_day = np.searchsorted(t, t-day*MINUTE, side="right")
    day_q = prefix[np.arange(count)+1] - prefix[left_day]
    left_window = np.searchsorted(t, t-L*MINUTE, side="right")
    window_q = prefix[np.arange(count)+1] - prefix[left_window]
    # Recent broken gaps are excluded even when a shorter L-window is intact.
    broken_stamps = t[series.broken]
    recent_breaks = np.searchsorted(broken_stamps, t, side="right") - np.searchsorted(
        broken_stamps, t-recent*MINUTE, side="right")
    return ((np.arange(count) >= history) & (day_q >= 240*n_usdt)
            & (window_q >= 10*n_usdt*L) & valid_window(series, L)
            & (recent_breaks == 0))


def eligible_swap(swap, spots, intervals, L, n_usdt, history=10_080, day=1440, recent=60):
    count = len(swap.times)
    result = np.zeros(count, dtype=bool)
    own = (np.arange(count) >= history) & valid_window(swap, L)
    broken_stamps = swap.times[swap.broken]
    own &= (np.searchsorted(broken_stamps, swap.times, side="right") -
            np.searchsorted(broken_stamps, swap.times-recent*MINUTE, side="right") == 0)
    spot_cache = {}
    for _, start, end, spot_id in intervals:
        spot = spots.get(spot_id)
        if spot is None or not len(spot.times):
            continue
        left = np.searchsorted(swap.times, start)
        right = np.searchsorted(swap.times, end)
        indices = np.arange(left, right)[own[left:right]]
        if not len(indices):
            continue
        pos = np.searchsorted(spot.times, swap.times[indices])
        present = (pos < len(spot.times)) & (spot.times[np.minimum(pos, len(spot.times)-1)] == swap.times[indices])
        if spot_id not in spot_cache:
            spot_cache[spot_id] = eligible_spot(spot, L, n_usdt, history, day, recent)
        values = spot_cache[spot_id]
        result[indices[present]] = values[pos[present]]
    return result
