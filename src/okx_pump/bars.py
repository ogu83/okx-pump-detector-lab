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
    if np.any(differences <= 0) or np.any(series.times % MINUTE):
        raise ValueError("timestamps must be unique sorted minutes")
    if np.all(differences == MINUTE):
        return series
    fields = [[] for _ in range(7)]
    for i, stamp in enumerate(series.times):
        missing = 0 if i == 0 else (int(stamp - series.times[i-1]) // MINUTE - 1)
        if i and (stamp - series.times[i-1]) % MINUTE:
            raise ValueError("off-grid gap")
        if 0 < missing <= 5:
            prev = float(series.close[i-1])
            for j in range(missing):
                values = (int(series.times[i-1] + (j+1)*MINUTE), prev, prev, prev, prev, 0., False)
                for dest, value in zip(fields, values):
                    dest.append(value)
        values = (int(stamp), float(series.open[i]), float(series.high[i]), float(series.low[i]),
                  float(series.close[i]), float(series.volume[i]), bool(series.broken[i] or missing > 5))
        for dest, value in zip(fields, values):
            dest.append(value)
    return BarSeries(series.inst_id, np.asarray(fields[0], dtype=np.int64),
                     *[np.asarray(field, dtype=float) for field in fields[1:6]],
                     np.asarray(fields[6], dtype=bool))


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
