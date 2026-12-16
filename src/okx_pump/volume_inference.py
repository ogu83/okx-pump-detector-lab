"""Predeclared A2 volume-only inference rule; frozen before evaluation."""

from statistics import median


def quote_volume(base_or_contracts, high, low, close, ctval=1):
    return base_or_contracts * ctval * (high + low + close) / 3


def float_ohlc_equal(left, right):
    return tuple(map(float, left)) == tuple(map(float, right))


def infer_turnover_ratio(spot_base, swap_contracts, published_ctvals):
    """Rule 1: nearest observed ctVal to median spot-base / swap-contract ratio.

    Inputs are aligned, overlapping, positive-volume minutes. Ties select the
    smaller ctVal. This assumes comparable base turnover at the two venues.
    """
    ratios = [s / w for s, w in zip(spot_base, swap_contracts, strict=True) if s > 0 and w > 0]
    if not ratios:
        return None
    estimate = median(ratios)
    return min(sorted(set(published_ctvals)), key=lambda value: (abs(value - estimate), value))


RULES = (("turnover_ratio", infer_turnover_ratio),)
