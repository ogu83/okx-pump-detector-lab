"""Cell scores, UTC-day bootstrap, concentration and concurrency (C7, C9, C10)."""

from collections import defaultdict
from datetime import UTC, datetime

import numpy as np


def bootstrap_lower(nets, days, samples=10_000, seed=20261215):
    nets = np.asarray(nets, dtype=float)
    days = np.asarray(days)
    if not len(nets):
        return None
    unique, inverse = np.unique(days, return_inverse=True)
    counts = np.bincount(inverse)
    sums = np.bincount(inverse, weights=nets)
    rng = np.random.default_rng(seed)
    means = np.empty(samples)
    for i in range(samples):
        draw = rng.integers(0, len(unique), size=len(unique))
        means[i] = sums[draw].sum()/counts[draw].sum()
    return float(np.percentile(means, 2.5, method="linear"))


def max_concurrency(intervals):
    points = []
    for entry, exit in intervals:
        points.extend(((entry, 1), (exit, -1)))
    # Open intervals are (entry, exit]; an event ending at t does not overlap
    # one entering at t, so exits sort before entries.
    active = peak = 0
    for _, change in sorted(points):
        active += change
        peak = max(peak, active)
    return peak


def concentration(bases, nets):
    total = sum(nets)
    if total <= 0:
        return float("inf")
    sums = defaultdict(float)
    for base, net in zip(bases, nets, strict=True):
        sums[base] += net
    return max(sums.values())/total if sums else 0.


def score_events(events, bootstrap_seed=20261215):
    if not events:
        return {"n": 0, "mean": None, "median": None, "total": 0., "hit_rate": None,
                "lower": None, "max_concurrency": 0, "concentration": None,
                "top_base": None, "top5_bases": [], "yearly": {}}
    nets = np.asarray([event["net"] for event in events])
    days = np.asarray([event["signal_time"]//86_400_000 for event in events])
    base_stats = defaultdict(lambda: {"events": 0, "net": 0.})
    year_stats = defaultdict(list)
    for event in events:
        base = event["inst_id"].split("-USDT")[0]
        base_stats[base]["events"] += 1
        base_stats[base]["net"] += event["net"]
        year = str(datetime.fromtimestamp(event["signal_time"]/1000, UTC).year)
        year_stats[year].append(event["net"])
    top_base = sorted(base_stats, key=lambda base: (-base_stats[base]["net"], base))[0]
    top5 = sorted(base_stats, key=lambda base: (-base_stats[base]["events"], base))[:5]
    return {"n": len(events), "mean": float(nets.mean()), "median": float(np.median(nets)),
            "total": float(nets.sum()), "hit_rate": float(np.mean(nets>0)),
            "lower": bootstrap_lower(nets, days, seed=bootstrap_seed),
            "max_concurrency": max_concurrency([(e["entry_time"], e["exit_time"]) for e in events]),
            "concentration": concentration([e["inst_id"].split("-USDT")[0] for e in events], nets),
            "top_base": top_base,
            "top5_bases": [{"base": base, **base_stats[base]} for base in top5],
            "yearly": {year: {"events": len(values), "mean": float(np.mean(values))}
                       for year, values in sorted(year_stats.items())}}
