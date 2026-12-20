"""Stage 1d evaluator: fade v2 rollover entry on swap only, four cells (docs/stage-1d-proposal.md).

Frozen by the approved proposal and the D1-D8 clarifications in agent_prompt_8; no parameter
may change after any 1d return is computed. Swap side only; spot eligibility work is done but
no spot signal or continuation cell exists here.
"""

import hashlib
import json
import subprocess
import time
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from .baseline import BaselineAccumulator, valid_random_minutes
from .bars import MINUTE
from .eligibility import eligible_swap
from .loader import load_snapshot
from .metrics import score_events
from .selection import choose_cell, gate_failures
from .signal import baseline_windows, emit_signals
from .trades import execute, execute_rollover, trade_arrays
from .evaluate import _funding_by_inst, _normal
from .guard import timestamp_ms

import ctypes
from ctypes import wintypes


def peak_working_set_bytes():
    """Peak working set (bytes) of this process since start, on Windows; None elsewhere."""
    try:
        psapi = ctypes.windll.psapi
    except AttributeError:
        return None

    class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t)]

    kernel32 = ctypes.windll.kernel32
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD]
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    counters = PROCESS_MEMORY_COUNTERS()
    counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
    handle = kernel32.GetCurrentProcess()
    if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
        return int(counters.PeakWorkingSetSize)
    return None


SWAP_START = timestamp_ms("2021-08-31T16:00:00Z")
DEVELOPMENT_END = timestamp_ms("2023-05-31T16:00:00Z")
SWAP_HALF = timestamp_ms("2022-07-17T00:00:00Z")

# Stage 1d frozen constants (D8).
L = 15
H = 15
THETAS = (0.10, 0.20)
ENTRY_MODES = ("immediate", "rollover")
SLIP_FACTOR = 0.25
BOOTSTRAP_SEED = 20261220
DEV_SEEDS = range(202612200000, 202612201000)
# The holdout baseline range 202612201000..202612201999 is deliberately absent here.


def _month_pass(snapshot, months, current_month, n_usdt, timings, accumulators):
    began = time.perf_counter()
    products, pair_rows, funding_rows = load_snapshot(snapshot, months)
    timings["load"] += time.perf_counter() - began
    spot = products["spot_candles"]
    swap = products["swap_candles"]
    pairs = defaultdict(list)
    for row in pair_rows:
        pairs[row["swap_id"]].append((row["swap_id"], row["start"], row["end"], row["spot_id"]))
    funding = _funding_by_inst(funding_rows)
    month_start = timestamp_ms(f"{current_month}-01T00:00:00Z")
    year, month = map(int, current_month.split("-"))
    next_year, next_month = (year + 1, 1) if month == 12 else (year, month + 1)
    month_end = timestamp_ms(f"{next_year:04}-{next_month:02}-01T00:00:00Z")

    prepared = {}          # inst -> (eligible, baseline)
    emitted_cache = {}     # (inst, theta) -> all emitted signal indices
    trade_cache = {}       # inst -> trade_arrays projection
    began = time.perf_counter()
    for inst, series in swap.items():
        eligible = eligible_swap(series, spot, pairs[inst], L, n_usdt)
        base = baseline_windows(series.volume, series.broken, L, times=series.times)
        prepared[inst] = (eligible, base)
    timings["eligibility_swap"] += time.perf_counter() - began

    all_events = defaultdict(list)
    all_dropped = defaultdict(lambda: defaultdict(int))
    empty = (np.array([], dtype=np.int64), np.array([]))
    for theta in THETAS:
        for mode in ENTRY_MODES:
            cell_events = []
            candidate_returns = []
            dropped_events = defaultdict(int)
            signal_by_inst = {}
            began_t = time.perf_counter()
            for inst, series in swap.items():
                eligible, base = prepared[inst]
                key = (inst, theta)
                if key not in emitted_cache:
                    emitted_cache[key] = emit_signals(series, eligible, L, theta, base)
                emitted_all = emitted_cache[key]
                signal_by_inst[inst] = emitted_all
                emitted = emitted_all[(series.times[emitted_all] + MINUTE >= max(SWAP_START, month_start)) &
                                      (series.times[emitted_all] + MINUTE < min(DEVELOPMENT_END, month_end))]
                ft, fr = funding.get(inst, empty)
                for index in emitted:
                    if mode == "immediate":
                        event, reason = execute(series, int(index), H, "short", "swap", ft, fr,
                                                factor=SLIP_FACTOR, end=DEVELOPMENT_END)
                    else:
                        event, reason = execute_rollover(series, int(index), H, "short", "swap",
                                                         ft, fr, factor=SLIP_FACTOR,
                                                         end=DEVELOPMENT_END)
                    if event is None:
                        dropped_events[reason] += 1
                    else:
                        cell_events.append(event)
            timings["trades_swap"] += time.perf_counter() - began_t
            cell_events.sort(key=lambda event: (event["signal_time"], event["inst_id"]))
            began_s = time.perf_counter()
            for event in cell_events:
                inst_id = event["inst_id"]
                series = swap[inst_id]
                index = int(np.searchsorted(series.times, event["signal_time"] - MINUTE))
                signals = series.times[signal_by_inst[inst_id]]
                options = valid_random_minutes(series.times, prepared[inst_id][0], index,
                                               signals, H, SWAP_START, DEVELOPMENT_END)
                if inst_id not in trade_cache:
                    ft, fr = funding.get(inst_id, empty)
                    trade_cache[inst_id] = trade_arrays(series, H, "short", "swap", ft, fr,
                                                        factor=SLIP_FACTOR, end=DEVELOPMENT_END)
                projection = trade_cache[inst_id]
                valid_options = options[projection["reason"][options] == None]  # noqa: E711
                candidate_returns.append(projection["net"][valid_options])
            accumulators[(theta, mode)].consume(candidate_returns)
            timings["baseline_projection_swap"] += time.perf_counter() - began_s
            all_events[(theta, mode)] = cell_events
            all_dropped[(theta, mode)] = dict(dropped_events)
    return all_events, all_dropped


def evaluate_1d(snapshot: Path, n_usdt=1000, seeds=DEV_SEEDS, timings=None, months=None):
    if timings is None:
        timings = defaultdict(float)
    discovered = sorted({path.parent.name.removeprefix("month=")
                         for path in (snapshot / "swap_candles").rglob("*.parquet")})
    if months is not None:
        selected = set(months)
        discovered = [month for month in discovered if month in selected]
    months = discovered
    collected_events = defaultdict(list)
    collected_dropped = defaultdict(lambda: defaultdict(int))
    accumulators = defaultdict(lambda: BaselineAccumulator(seeds))
    for index, month in enumerate(months):
        context = set(months[max(0, index - 1):min(len(months), index + 2)])
        events, dropped = _month_pass(snapshot, context, month, n_usdt, timings, accumulators)
        for key in events:
            collected_events[key].extend(events[key])
            for reason, count in dropped[key].items():
                collected_dropped[key][reason] += count
    cells = []
    for theta in THETAS:
        for mode in ENTRY_MODES:
            key = (theta, mode)
            events = collected_events[key]
            scores = accumulators[key].scores()
            began = time.perf_counter()
            metrics = score_events(events, bootstrap_seed=BOOTSTRAP_SEED)
            timings["bootstrap_metrics_swap"] += time.perf_counter() - began
            halves = [[event["net"] for event in events if (event["signal_time"] < SWAP_HALF) == first]
                      for first in (True, False)]
            metrics.update(theta=theta, L=L, H=H, direction="fade", entry=mode,
                           beats=sum(metrics["mean"] is not None and score["mean"] is not None
                                     and metrics["mean"] > score["mean"] for score in scores),
                           baseline_seed_scores=scores,
                           dropped=dict(collected_dropped[key]),
                           half_means=[float(np.mean(values)) if values else None
                                       for values in halves])
            cells.append(metrics)
    selected = choose_cell(cells)
    failures = gate_failures(selected)
    if selected is not None and not failures:
        verdict = "Stage 1d development screen PASS (holdout required)"
    else:
        verdict = "Stage 1d FAIL"
    return {"snapshot": str(snapshot), "n_usdt": n_usdt, "slippage_factor": SLIP_FACTOR,
            "cells": cells, "selected": (selected and {key: selected[key] for key in
                  ("theta", "L", "H", "direction", "entry")}), "gates_failed": failures,
            "verdict": verdict}


def run_1d(snapshot: Path, out: Path, n_usdt=1000, timings=None, months=None):
    wall_start = datetime.now(UTC).isoformat()
    if timings is None:
        timings = defaultdict(float)
    result = evaluate_1d(snapshot, n_usdt, timings=timings, months=months)
    manifest_path = snapshot / "manifest.json"
    result["snapshot_manifest_sha256"] = (hashlib.sha256(manifest_path.read_bytes()).hexdigest()
                                          if manifest_path.exists() else None)
    result["engine_commit"] = subprocess.run(["git", "rev-parse", "HEAD"], check=True,
                                              capture_output=True, text=True).stdout.strip()
    result["development_window_utc"] = {"swap_start": "2021-08-31T16:00:00Z",
                                        "end": "2023-05-31T16:00:00Z"}
    report = _normal(result)
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "report.json"
    md_path = out / "report.md"
    json_path.write_bytes((json.dumps(report, sort_keys=True, indent=2, allow_nan=False) + "\n").encode())
    lines = ["# Stage 1d evaluation", "",
             f"N = {n_usdt} USDT; slippage factor = {SLIP_FACTOR:g}; swap fade only.", "",
             f"Verdict: **{report['verdict']}**.", "",
             "| Entry | Theta | Events | Mean net | Lower bound | Beats | no_trigger | rollover_gap | missing_entry | window_end | missing_exit | funding_gap |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for cell in report["cells"]:
        drops = cell["dropped"]
        lines.append(
            f"| {cell['entry']} | {cell['theta']} | {cell['n']} | {cell['mean']} | "
            f"{cell['lower']} | {cell['beats']} | {drops.get('no_trigger', 0)} | "
            f"{drops.get('rollover_gap', 0)} | {drops.get('missing_entry', 0)} | "
            f"{drops.get('window_end', 0)} | {drops.get('missing_exit', 0)} | "
            f"{drops.get('funding_gap', 0)} |")
    md_path.write_bytes(("\n".join(lines) + "\n").encode())
    hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
              for path in (json_path, md_path)}
    (out / "hashes.json").write_bytes((json.dumps(hashes, sort_keys=True, indent=2) + "\n").encode())
    wall_end = datetime.now(UTC).isoformat()
    peak = peak_working_set_bytes()
    (out / "run-metadata.json").write_bytes((json.dumps(
        {"wall_start_utc": wall_start, "wall_end_utc": wall_end,
         "stages_seconds": dict(timings),
         "peak_working_set_bytes": peak}, sort_keys=True, indent=2) + "\n").encode())
    return report
