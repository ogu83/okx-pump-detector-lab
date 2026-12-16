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
    slots = times // FUNDING_INTERVAL * FUNDING_INTERVAL
    nominal = (times - slots) <= MINUTE
    dated = np.where(nominal, slots, times)
    selected = (dated > entry_time) & (dated <= exit_time)
    first = (entry_time // FUNDING_INTERVAL + 1)*FUNDING_INTERVAL
    for slot in range(first, exit_time+1, FUNDING_INTERVAL):
        if not np.any(nominal & (slots == slot)):
            return None
    total = float(rates[selected].sum())
    return total if direction == "short" else -total


def execute(series, index, H, direction, venue, funding_times=None, funding_rates=None,
            factor=.25, end=None):
    entry = index+1
    if entry >= len(series.times) or series.times[entry] != series.times[index]+MINUTE:
        return None, "missing_entry"
    intended = series.times[entry] + H*MINUTE
    if end is not None and intended+MINUTE >= end:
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
    if end is not None and series.times[exit_index]+MINUTE >= end:
        return None, "window_end"
    funding = 0.
    if venue == "swap":
        funding = funding_credit(series.times[entry]+MINUTE, series.times[exit_index]+MINUTE,
                                 funding_times, funding_rates, direction)
        if funding is None:
            return None, "funding_gap"
    se = slippage(series.high[entry], series.low[entry], series.close[entry], factor)
    sx = slippage(series.high[exit_index], series.low[exit_index], series.close[exit_index], factor)
    net = trade_net(series.close[entry], series.close[exit_index], se, sx, direction, venue, funding)
    return {"signal_time": int(series.times[index]+MINUTE), "entry_time": int(series.times[entry]+MINUTE),
            "exit_time": int(series.times[exit_index]+MINUTE), "inst_id": series.inst_id,
            "net": net}, None


def trade_arrays(series, H, direction, venue, funding_times=None, funding_rates=None,
                 factor=.25, end=None):
    """Project every possible signal minute, preserving execute's drop precedence."""
    t = series.times
    n = len(t)
    net = np.full(n, np.nan)
    reason = np.full(n, None, dtype=object)
    if not n:
        return {"net": net, "reason": reason}
    index = np.arange(n)
    entry = index+1
    safe_entry = np.minimum(entry, n-1)
    active = (entry < n) & (t[safe_entry] == t+MINUTE)
    reason[~active] = "missing_entry"
    intended = t[safe_entry]+H*MINUTE
    if end is not None:
        invalid = active & (intended+MINUTE >= end)
        reason[invalid] = "window_end"
        active &= ~invalid
    exit_index = np.searchsorted(t, intended)
    missing = active & (exit_index >= n)
    reason[missing] = "missing_exit"
    active &= ~missing
    safe_exit = np.minimum(exit_index, n-1)
    broken_indices = np.flatnonzero(series.broken)
    if len(broken_indices):
        positions = np.searchsorted(broken_indices, entry+1)
        next_broken = broken_indices[np.minimum(positions, len(broken_indices)-1)]
        forced = (positions < len(broken_indices)) & (next_broken <= exit_index)
    else:
        next_broken = np.zeros(n, dtype=np.int64)
        forced = np.zeros(n, dtype=bool)
    actual_exit = np.where(forced, next_broken, safe_exit)
    missing = active & ~forced & (t[safe_exit] != intended)
    reason[missing] = "missing_exit"
    active &= ~missing
    if end is not None:
        invalid = active & (t[actual_exit]+MINUTE >= end)
        reason[invalid] = "window_end"
        active &= ~invalid
    credit = np.zeros(n, dtype=float)
    if venue == "swap":
        ft = np.asarray(funding_times if funding_times is not None else [], dtype=np.int64)
        fr = np.asarray(funding_rates if funding_rates is not None else [], dtype=float)
        slots = ft//FUNDING_INTERVAL*FUNDING_INTERVAL
        nominal = (ft-slots) <= MINUTE
        dated = np.where(nominal, slots, ft)
        order = np.argsort(dated, kind="stable")
        dated, sorted_rates = dated[order], fr[order]
        prefix = np.r_[0., np.cumsum(sorted_rates)]
        entry_close = t[safe_entry]+MINUTE
        exit_close = t[actual_exit]+MINUTE
        left = np.searchsorted(dated, entry_close, side="right")
        right = np.searchsorted(dated, exit_close, side="right")
        credit = prefix[right]-prefix[left]
        if direction != "short":
            credit = -credit
        nominal_slots = np.unique(slots[nominal])
        observed = (np.searchsorted(nominal_slots, exit_close, side="right") -
                    np.searchsorted(nominal_slots, entry_close, side="right"))
        expected = exit_close//FUNDING_INTERVAL - entry_close//FUNDING_INTERVAL
        invalid = active & (observed < expected)
        reason[invalid] = "funding_gap"
        active &= ~invalid
    entry_slip = np.maximum(.001, factor*(series.high[safe_entry]-series.low[safe_entry]) /
                            series.close[safe_entry])
    exit_slip = np.maximum(.001, factor*(series.high[actual_exit]-series.low[actual_exit]) /
                           series.close[actual_exit])
    if direction == "long":
        gross = (series.close[actual_exit]*(1-exit_slip) /
                 (series.close[safe_entry]*(1+entry_slip)) - 1)
    else:
        gross = (1 - series.close[actual_exit]*(1+exit_slip) /
                 (series.close[safe_entry]*(1-entry_slip)))
    net[active] = (gross-2*FEES[venue]+credit)[active]
    return {"net": net, "reason": reason}
