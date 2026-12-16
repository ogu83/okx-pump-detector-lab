"""Price and volume signals with skipped broken windows (C2, C4)."""

import numpy as np
import pandas as pd

from .bars import valid_window


def baseline_windows(volume, broken, L, history=10_080, times=None):
    """Median of prior non-overlapping L-minute windows at each end minute."""
    volume = np.asarray(volume, dtype=float)
    broken = np.asarray(broken, dtype=bool)
    n = len(volume)
    if not n:
        return np.array([], dtype=float)
    positions = (np.asarray(times, dtype=np.int64) - int(times[0]))//60_000 if times is not None else np.arange(n)
    if np.any(np.diff(positions) <= 0):
        raise ValueError("baseline times must be sorted unique minutes")
    dense_n = int(positions[-1])+1
    dense_volume = np.full(dense_n, np.nan)
    dense_volume[positions] = volume
    dense_broken = np.zeros(dense_n, dtype=bool)
    dense_broken[positions] = broken
    prefix = np.r_[0., np.cumsum(np.nan_to_num(dense_volume, nan=0.))]
    present = np.r_[0, np.cumsum(np.isfinite(dense_volume).astype(np.int64))]
    breaks = np.r_[0, np.cumsum(dense_broken.astype(np.int64))]
    q = np.full(dense_n, np.nan)
    idx = np.arange(L, dense_n)
    good = ((present[idx+1]-present[idx-L+1] == L) &
            (breaks[idx+1]-breaks[idx-L+1] == 0))
    q[idx[good]] = prefix[idx[good]+1] - prefix[idx[good]-L+1]
    result = np.full(dense_n, np.nan)
    k = history // L
    for offset in range(L):
        ends = np.arange(offset, dense_n, L)
        prior = pd.Series(q[ends]).shift(1).rolling(k, min_periods=1).median().to_numpy()
        result[ends] = prior
    return result[positions]


def emit_signals(series, eligible, L, theta, baseline=None, cooldown=120):
    n = len(series.times)
    if baseline is None:
        baseline = baseline_windows(series.volume, series.broken, L, times=series.times)
    prefix = np.r_[0., np.cumsum(series.volume)]
    idx = np.arange(L, n)
    q = prefix[idx+1] - prefix[idx-L+1]
    valid = valid_window(series, L)
    fires = idx[(valid[idx] & eligible[idx] & (series.close[idx] / series.close[idx-L] - 1 >= theta)
                 & np.isfinite(baseline[idx]) & (baseline[idx] > 0) & (q >= 5*baseline[idx]))]
    emitted = []
    last = -10**12
    for i in fires:
        if series.times[i] - last >= cooldown*60_000:
            emitted.append(int(i))
            last = series.times[i]
    return np.asarray(emitted, dtype=np.int64)
