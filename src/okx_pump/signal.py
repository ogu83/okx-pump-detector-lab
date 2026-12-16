"""Price and volume signals with skipped broken windows (C2, C4)."""

import numpy as np
import pandas as pd

from .bars import valid_window


def baseline_windows(volume, broken, L, history=10_080):
    """Median of prior non-overlapping L-minute windows at each end minute."""
    volume = np.asarray(volume, dtype=float)
    broken = np.asarray(broken, dtype=bool)
    n = len(volume)
    result = np.full(n, np.nan)
    prefix = np.r_[0., np.cumsum(volume)]
    breaks = np.r_[0, np.cumsum(broken.astype(np.int64))]
    q = np.full(n, np.nan)
    idx = np.arange(L, n)
    good = (breaks[idx+1] - breaks[idx-L+1]) == 0
    q[idx[good]] = prefix[idx[good]+1] - prefix[idx[good]-L+1]
    k = history // L
    for offset in range(L):
        positions = np.arange(offset, n, L)
        prior = pd.Series(q[positions]).shift(1).rolling(k, min_periods=1).median().to_numpy()
        result[positions] = prior
    return result


def emit_signals(series, eligible, L, theta, baseline=None, cooldown=120):
    n = len(series.times)
    if baseline is None:
        baseline = baseline_windows(series.volume, series.broken, L)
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
