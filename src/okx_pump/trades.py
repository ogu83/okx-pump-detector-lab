"""One-minute reaction fills, costs and funding (C5, C6)."""

import numpy as np

from .bars import MINUTE

FUNDING_INTERVAL = 8 * 3_600_000
FEES = {"spot": .001, "swap": .0005}


def slippage(high, low, close, factor=.25):
    return max(.001, factor * (high-low)/close)


def trade_net(entry, exit, slip_entry, slip_exit, direction, venue, funding=0):
    if direction == "long":
        gross = exit*(1-slip_exit)/(entry*(1+slip_entry)) - 1
    else:
        gross = 1 - exit*(1+slip_exit)/(entry*(1-slip_entry))
    return gross - 2*FEES[venue] + funding


def funding_credit(entry_time, exit_time, times, rates, direction):
    times = np.asarray(times, dtype=np.int64)
    rates = np.asarray(rates, dtype=float)
    left, right = np.searchsorted(times, [entry_time, exit_time], side="right")
    selected = times[left:right]
    first = (entry_time // FUNDING_INTERVAL + 1)*FUNDING_INTERVAL
    for slot in range(first, exit_time+1, FUNDING_INTERVAL):
        if not np.any((selected >= slot) & (selected <= slot+MINUTE)):
            return None
    total = float(rates[left:right].sum())
    return total if direction == "short" else -total


def execute(series, index, H, direction, venue, funding_times=None, funding_rates=None,
            factor=.25, end=None):
    entry = index+1
    if entry >= len(series.times) or series.times[entry] != series.times[index]+MINUTE:
        return None, "missing_entry"
    intended = series.times[entry] + H*MINUTE
    if end is not None and intended >= end:
        return None, "window_end"
    exit_index = np.searchsorted(series.times, intended)
    if exit_index >= len(series.times):
        return None, "missing_exit"
    # A broken gap forces exit at the first bar after it; retain that bar's close.
    broken = np.flatnonzero(series.broken[entry+1:exit_index+1])
    if len(broken):
        exit_index = entry+1+int(broken[0])
    elif series.times[exit_index] != intended:
        return None, "missing_exit"
    if end is not None and series.times[exit_index] >= end:
        return None, "window_end"
    funding = 0.
    if venue == "swap":
        funding = funding_credit(series.times[entry], series.times[exit_index],
                                 funding_times, funding_rates, direction)
        if funding is None:
            return None, "funding_gap"
    se = slippage(series.high[entry], series.low[entry], series.close[entry], factor)
    sx = slippage(series.high[exit_index], series.low[exit_index], series.close[exit_index], factor)
    net = trade_net(series.close[entry], series.close[exit_index], se, sx, direction, venue, funding)
    return {"signal_time": int(series.times[index]), "entry_time": int(series.times[entry]),
            "exit_time": int(series.times[exit_index]), "inst_id": series.inst_id,
            "net": net}, None
