"""Evaluate the fixed development grid; P2 runs this on synthetic data only."""

import argparse
import hashlib
import json
import subprocess
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from .baseline import BaselineAccumulator, valid_random_minutes
from .bars import MINUTE
from .eligibility import eligible_spot, eligible_swap
from .loader import load_snapshot
from .metrics import score_events
from .selection import choose_cell, gate_failures
from .signal import baseline_windows, emit_signals
from .trades import execute, trade_arrays
from .guard import timestamp_ms
from datetime import UTC, datetime

SPOT_START = timestamp_ms("2020-01-01T16:00:00Z")
SWAP_START = timestamp_ms("2021-08-31T16:00:00Z")
DEVELOPMENT_END = timestamp_ms("2023-05-31T16:00:00Z")
SPOT_HALF = timestamp_ms("2021-09-15T00:00:00Z")
SWAP_HALF = timestamp_ms("2022-07-17T00:00:00Z")


def _normal(value):
    if isinstance(value, dict):
        return {key: _normal(item) for key, item in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [_normal(item) for item in value]
    if isinstance(value, (float, np.floating)):
        return float(f"{value:.12g}") if np.isfinite(value) else None
    if isinstance(value, np.integer):
        return int(value)
    return value


def _funding_by_inst(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["inst_id"]].append((row["funding_time"], row["funding_rate"]))
    return {key: (np.array([t for t, _ in sorted(items)], dtype=np.int64),
                  np.array([v for _, v in sorted(items)])) for key, items in grouped.items()}


def month_pass(snapshot, months, current_month, n_usdt, slip_factor, timings, accumulators):
    began = time.perf_counter()
    products, pair_rows, funding_rows = load_snapshot(snapshot, months)
    timings["load"] += time.perf_counter()-began
    spot = products["spot_candles"]
    swap = products["swap_candles"]
    pairs = defaultdict(list)
    for row in pair_rows:
        pairs[row["swap_id"]].append((row["swap_id"], row["start"], row["end"], row["spot_id"]))
    funding = _funding_by_inst(funding_rows)
    all_events = {}
    all_dropped = {}
    prepared = {}
    emitted_cache = {}
    trade_cache = {}
    month_start = timestamp_ms(f"{current_month}-01T00:00:00Z")
    year, month = map(int, current_month.split("-"))
    next_year, next_month = (year+1, 1) if month == 12 else (year, month+1)
    month_end = timestamp_ms(f"{next_year:04}-{next_month:02}-01T00:00:00Z")
    for direction, instruments, venue, start, half in (
            ("continuation", spot, "spot", SPOT_START, SPOT_HALF),
            ("fade", swap, "swap", SWAP_START, SWAP_HALF)):
        side = "long" if venue == "spot" else "short"
        for L in (5, 15):
            for theta in (.05, .10):
                for H in (15, 60):
                    cell_events = []
                    candidate_returns = []
                    dropped_events = defaultdict(int)
                    signal_by_inst = {}
                    eligibility_by_inst = {}
                    for inst, series in instruments.items():
                        began = time.perf_counter()
                        key = (venue, inst, L)
                        if key not in prepared:
                            eligible = (eligible_spot(series, L, n_usdt) if venue == "spot" else
                                        eligible_swap(series, spot, pairs[inst], L, n_usdt))
                            prepared[key] = (eligible, baseline_windows(series.volume, series.broken, L,
                                                                         times=series.times))
                        eligible, base = prepared[key]
                        eligibility_by_inst[inst] = eligible
                        signal_key = (venue, inst, L, theta)
                        if signal_key not in emitted_cache:
                            emitted_cache[signal_key] = emit_signals(series, eligible, L, theta, base)
                        emitted_all = emitted_cache[signal_key]
                        signal_by_inst[inst] = emitted_all
                        emitted = emitted_all[(series.times[emitted_all]+MINUTE >= max(start, month_start)) &
                                              (series.times[emitted_all]+MINUTE < min(DEVELOPMENT_END, month_end))]
                        timings[f"eligibility_signals_{venue}"] += time.perf_counter()-began
                        ft, fr = funding.get(inst, (np.array([], dtype=np.int64), np.array([])))
                        began = time.perf_counter()
                        for index in emitted:
                            event, reason = execute(series, int(index), H, side, venue, ft, fr,
                                                    factor=slip_factor, end=DEVELOPMENT_END)
                            if event is None:
                                dropped_events[reason] += 1
                            else:
                                cell_events.append(event)
                        timings[f"trades_{venue}"] += time.perf_counter()-began
                    cell_events.sort(key=lambda event: (event["signal_time"], event["inst_id"]))
                    began = time.perf_counter()
                    for event in cell_events:
                        inst = event["inst_id"]
                        series = instruments[inst]
                        index = int(np.searchsorted(series.times, event["signal_time"]-MINUTE))
                        signals = series.times[signal_by_inst[inst]]
                        options = valid_random_minutes(series.times, eligibility_by_inst[inst], index,
                                                       signals, H, start, DEVELOPMENT_END)
                        trade_key = (venue, inst, H)
                        if trade_key not in trade_cache:
                            ft, fr = funding.get(inst, (np.array([], dtype=np.int64), np.array([])))
                            trade_cache[trade_key] = trade_arrays(series, H, side, venue, ft, fr,
                                                                   factor=slip_factor, end=DEVELOPMENT_END)
                        projection = trade_cache[trade_key]
                        valid_options = options[projection["reason"][options] == None]  # noqa: E711
                        candidate_returns.append(projection["net"][valid_options])
                    timings[f"baseline_projection_{venue}"] += time.perf_counter()-began
                    key = (direction, L, theta, H)
                    all_events[key] = cell_events
                    began = time.perf_counter()
                    accumulators[key].consume(candidate_returns)
                    timings[f"seeds_{venue}"] += time.perf_counter()-began
                    all_dropped[key] = dict(dropped_events)
    return all_events, all_dropped


def evaluate_tree(snapshot: Path, n_usdt=1000, slip_factor=.25,
                  seeds=range(202612150000, 202612151000), timings=None):
    if timings is None:
        timings = defaultdict(float)
    months = sorted({path.parent.name.removeprefix("month=") for product in
                     ("spot_candles", "swap_candles") for path in (snapshot/product).rglob("*.parquet")})
    collected_events = defaultdict(list)
    collected_dropped = defaultdict(lambda: defaultdict(int))
    accumulators = defaultdict(lambda: BaselineAccumulator(seeds))
    for index, month in enumerate(months):
        context = set(months[max(0, index-1):min(len(months), index+2)])
        events, dropped = month_pass(snapshot, context, month, n_usdt, slip_factor,
                                     timings, accumulators)
        for key in events:
            collected_events[key].extend(events[key])
            for reason, count in dropped[key].items():
                collected_dropped[key][reason] += count
    cells = []
    for direction, start, half in (("continuation", SPOT_START, SPOT_HALF),
                                    ("fade", SWAP_START, SWAP_HALF)):
        for L in (5, 15):
            for theta in (.05, .10):
                for H in (15, 60):
                    key = (direction, L, theta, H)
                    events = collected_events[key]
                    scores = accumulators[key].scores()
                    began = time.perf_counter()
                    metrics = score_events(events)
                    timings[f"bootstrap_metrics_{'spot' if direction == 'continuation' else 'swap'}"] += time.perf_counter()-began
                    halves = [[e["net"] for e in events if (e["signal_time"] < half) == first]
                              for first in (True, False)]
                    metrics.update(theta=theta, L=L, H=H, direction=direction,
                                   beats=sum(metrics["mean"] is not None and score["mean"] is not None
                                             and metrics["mean"] > score["mean"] for score in scores),
                                   baseline_seed_scores=scores,
                                   dropped=dict(collected_dropped[key]),
                                   half_means=[float(np.mean(values)) if values else None for values in halves])
                    cells.append(metrics)
    selected = choose_cell(cells)
    verdict = "Stage 1 PASS" if selected is not None and not gate_failures(selected) else "Stage 1 FAIL"
    return {"snapshot": str(snapshot), "n_usdt": n_usdt, "slippage_factor": slip_factor,
            "cells": cells, "selected": (selected and {key: selected[key] for key in
                  ("L", "theta", "H", "direction")}), "gates_failed": gate_failures(selected),
            "verdict": verdict}


def run(snapshot: Path, out: Path, n_usdt=1000, slip_factor=.25, informational=False,
        seeds=None, timings=None):
    wall_start = datetime.now(UTC).isoformat()
    if timings is None:
        timings = defaultdict(float)
    result = evaluate_tree(snapshot, n_usdt, slip_factor,
                           range(202612150000, 202612151000) if seeds is None else seeds,
                           timings=timings)
    manifest_path = snapshot/"manifest.json"
    result["snapshot_manifest_sha256"] = (hashlib.sha256(manifest_path.read_bytes()).hexdigest()
                                          if manifest_path.exists() else None)
    result["engine_commit"] = subprocess.run(["git", "rev-parse", "HEAD"], check=True,
                                              capture_output=True, text=True).stdout.strip()
    result["development_window_utc"] = {"spot_start": "2020-01-01T16:00:00Z",
                                         "swap_start": "2021-08-31T16:00:00Z",
                                         "end": "2023-05-31T16:00:00Z"}
    if informational:
        result["informational_only"] = True
        result.pop("selected")
        result.pop("gates_failed")
        result.pop("verdict")
    report = _normal(result)
    out.mkdir(parents=True, exist_ok=True)
    suffix = f"-info-n{n_usdt}-s{slip_factor:g}" if informational else ""
    json_path = out/f"report{suffix}.json"
    md_path = out/f"report{suffix}.md"
    json_path.write_bytes((json.dumps(report, sort_keys=True, indent=2, allow_nan=False)+"\n").encode())
    lines = ["# Stage 1 evaluation" if not informational else "# Informational sensitivity", "",
             f"N = {n_usdt} USDT; slippage factor = {slip_factor:g}.", ""]
    if not informational:
        lines += [f"Verdict: **{report['verdict']}**.", ""]
    lines += ["| Direction | L | Theta | H | Events | Mean net | Lower bound | Beats |",
              "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for cell in report["cells"]:
        lines.append(f"| {cell['direction']} | {cell['L']} | {cell['theta']} | {cell['H']} | "
                     f"{cell['n']} | {cell['mean']} | {cell['lower']} | {cell['beats']} |")
    md_path.write_bytes(("\n".join(lines)+"\n").encode())
    hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (json_path, md_path)}
    (out/f"hashes{suffix}.json").write_bytes((json.dumps(hashes, sort_keys=True, indent=2)+"\n").encode())
    wall_end = datetime.now(UTC).isoformat()
    (out/f"run-metadata{suffix}.json").write_bytes((json.dumps({"wall_start_utc": wall_start,
                 "wall_end_utc": wall_end, "stages_seconds": dict(timings)}, sort_keys=True, indent=2)+"\n").encode())
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--n-usdt", type=int, default=1000)
    parser.add_argument("--stage", choices=("1", "1d"), default="1",
                        help="Stage 1 runs the 16-cell grid; 1d runs the four swap-only fade cells")
    parser.add_argument("--info-n", type=int, choices=(10_000, 100_000), action="append", default=[])
    parser.add_argument("--info-slippage", type=float, choices=(.10, .50), action="append", default=[])
    parser.add_argument("--info-only", action="store_true", help="skip the already completed gated run")
    parser.add_argument("--months", type=str, default=None,
                        help="comma-separated YYYY-MM months to evaluate (timing only); default all")
    args = parser.parse_args()
    if args.stage == "1d":
        if args.info_n or args.info_slippage or args.info_only:
            parser.error("--stage 1d has no informational sensitivities")
        from .evaluate_1d import run_1d
        run_1d(args.snapshot, args.out, args.n_usdt,
               months=args.months.split(",") if args.months else None)
        return
    if args.n_usdt != 1000:
        parser.error("the gated run requires --n-usdt 1000; use --info-n for sensitivity")
    if not args.info_only:
        run(args.snapshot, args.out, args.n_usdt)
    for amount in args.info_n:
        run(args.snapshot, args.out, amount, informational=True)
    for factor in args.info_slippage:
        run(args.snapshot, args.out, args.n_usdt, factor, informational=True)


if __name__ == "__main__":
    main()
