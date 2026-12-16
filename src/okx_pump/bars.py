"""Minute bars, development guard and gap semantics (C1, C3)."""

from dataclasses import dataclass

import numpy as np

from .guard import HOLDOUT_MS

MINUTE = 60_000


@dataclass
class BarSeries:
    inst_id: str
    times: np.ndarray
    open: np.ndarray
    high: np.ndarray
    low: np.ndarray
    close: np.ndarray
    volume: np.ndarray
    broken: np.ndarray


def assert_development(times):
    if np.any(np.asarray(times) >= HOLDOUT_MS):
        raise ValueError("evaluator refuses sealed holdout bars")


def fill_gaps(series: BarSeries) -> BarSeries:
    assert_development(series.times)
    if len(series.times) < 2:
        return series
    differences = np.diff(series.times)
    if np.any(differences <= 0) or np.any(series.times % MINUTE) or np.any(differences % MINUTE):
        raise ValueError("timestamps must be unique sorted minutes")
    if np.all(differences == MINUTE):
        return series
    missing = differences//MINUTE-1
    fills = np.where((missing > 0) & (missing <= 5), missing, 0)
    original_pos = np.arange(len(series.times)) + np.r_[0, np.cumsum(fills)]
    size = int(len(series.times) + fills.sum())
    times = np.empty(size, dtype=np.int64)
    numbers = [np.empty(size, dtype=float) for _ in range(5)]
    broken = np.zeros(size, dtype=bool)
    times[original_pos] = series.times
    for target, source in zip(numbers, (series.open, series.high, series.low,
                                       series.close, series.volume)):
        target[original_pos] = source
    broken[original_pos] = series.broken | np.r_[False, missing > 5]
    gap_index = np.flatnonzero(fills)
    if len(gap_index):
        counts = fills[gap_index]
        owner = np.repeat(gap_index, counts)
        ordinal = np.arange(int(counts.sum())) - np.repeat(np.cumsum(counts)-counts, counts) + 1
        fill_pos = original_pos[owner] + ordinal
        times[fill_pos] = series.times[owner] + ordinal*MINUTE
        for target in numbers[:4]:
            target[fill_pos] = series.close[owner]
        numbers[4][fill_pos] = 0.
    return BarSeries(series.inst_id, times, *numbers, broken)


def segment_starts(series: BarSeries):
    starts = np.zeros(len(series.times), dtype=np.int64)
    if not len(starts):
        return starts
    starts[0] = 0
    for i in range(1, len(starts)):
        starts[i] = i if series.broken[i] else starts[i-1]
    return starts


def valid_window(series: BarSeries, length: int):
    index = np.arange(len(series.times))
    starts = segment_starts(series)
    return (index - starts >= length) & (series.times - series.times[np.maximum(0, index-length)] == length*MINUTE)
