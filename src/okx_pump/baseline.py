"""Seeded random-entry baseline (C8)."""

import numpy as np

from .bars import MINUTE


def valid_random_minutes(times, eligible, signal_index, signal_times, H, start, end,
                         radius=10_080, exclusion=120):
    center = times[signal_index]
    lo = np.searchsorted(times, center-radius*MINUTE, side="left")
    hi = np.searchsorted(times, center+radius*MINUTE, side="right")
    candidates = np.arange(lo, hi, dtype=np.int64)
    mask = eligible[candidates] & (times[candidates] >= start) & (times[candidates]+(H+1)*MINUTE < end)
    if len(signal_times):
        nearest = np.searchsorted(signal_times, times[candidates])
        distance = np.full(len(candidates), np.iinfo(np.int64).max, dtype=np.int64)
        right = nearest < len(signal_times)
        distance[right] = np.minimum(distance[right], abs(times[candidates[right]]-signal_times[nearest[right]]))
        left = nearest > 0
        distance[left] = np.minimum(distance[left], abs(times[candidates[left]]-signal_times[nearest[left]-1]))
        mask &= distance >= exclusion*MINUTE
    return candidates[mask]


def baseline_scores(candidate_returns, seeds=range(202612150000, 202612151000)):
    """Draw one ordered candidate for each event per seed; precomputed returns make 1,000 seeds cheap."""
    output = []
    for seed in seeds:
        rng = np.random.default_rng(seed)
        chosen = []
        dropped = 0
        for options in candidate_returns:
            if len(options):
                chosen.append(options[rng.integers(0, len(options))])
            else:
                dropped += 1
        output.append({"seed": seed, "mean": float(np.mean(chosen)) if chosen else None,
                       "dropped": dropped})
    return output
