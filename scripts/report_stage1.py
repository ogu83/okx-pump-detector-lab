"""Render the frozen P3 outputs after their hashes have been checked."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path("runs/p3-dev")
REPLAY = Path("runs/p3-dev-replay")
DEST = Path("docs/stage-1-result.md")


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def number(value, digits=6):
    return "n/a" if value is None else f"{value:.{digits}g}"


def cell_name(cell):
    if not cell:
        return "none (no cell reached 200 events)"
    return f"{cell['direction']}, L={cell['L']}, theta={cell['theta']}, H={cell['H']}"


def find_selected(report):
    selected = report.get("selected")
    return next((cell for cell in report["cells"] if selected and
                 all(cell[key] == selected[key] for key in ("direction", "L", "theta", "H"))), None)


def full_table(cells):
    lines = ["| Direction | L | Theta | H | n | Mean | Median | Total | Hit rate | Lower | Beats / 1000 | Top base (share) | Half means | Max concurrent | Dropped: entry / window / exit / funding | Baseline no draw |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | ---: | ---: | ---: |"]
    for cell in cells:
        drops = cell["dropped"]
        seeds = cell["baseline_seed_scores"]
        baseline_drop = seeds[0]["dropped"] if seeds else 0
        if any(seed["dropped"] != baseline_drop for seed in seeds):
            raise ValueError("baseline candidate drops differ across seeds")
        base = f"{cell['top_base']} ({number(cell['concentration'])})" if cell["top_base"] else "n/a"
        halves = " / ".join(number(value) for value in cell["half_means"])
        drop_text = " / ".join(str(drops.get(key, 0)) for key in
                               ("missing_entry", "window_end", "missing_exit", "funding_gap"))
        lines.append(f"| {cell['direction']} | {cell['L']} | {cell['theta']} | {cell['H']} | "
                     f"{cell['n']} | {number(cell['mean'])} | {number(cell['median'])} | "
                     f"{number(cell['total'])} | {number(cell['hit_rate'])} | {number(cell['lower'])} | "
                     f"{cell['beats']} | {base} | {halves} | {cell['max_concurrency']} | "
                     f"{drop_text} | {baseline_drop} |")
    return lines


def main():
    report_path = ROOT/"report.json"
    replay_path = REPLAY/"report.json"
    md_path = ROOT/"report.md"
    replay_md = REPLAY/"report.md"
    hashes = {"report.json": digest(report_path), "report.md": digest(md_path)}
    if hashes != {"report.json": digest(replay_path), "report.md": digest(replay_md)}:
        raise ValueError("gated replay is not byte-identical")
    report = read(report_path)
    meta = read(ROOT/"run-metadata.json")
    selected = find_selected(report)
    lines = [f"# {report['verdict']} | {cell_name(report.get('selected'))} | failed gates: "
             f"{', '.join(report['gates_failed']) or 'none'}", "",
             "This is the single development round on the pinned v2 snapshot. The gated size is N = 1,000 USDT.", "",
             "## Sixteen gated cells", ""]
    lines += full_table(report["cells"])
    lines += ["", "Net figures are unit-notional returns after the one-minute reaction delay, taker fees, "
              "modeled adverse slippage and swap funding. Baseline no draw counts events with no valid random "
              "entry, per seed; the candidate set is the same for all seeds.", ""]
    if selected:
        means = [item["mean"] for item in selected["baseline_seed_scores"] if item["mean"] is not None]
        percentiles = np.percentile(means, [5, 50, 95]) if means else [None]*3
        lines += ["## Selected cell detail", "",
                  f"Baseline seed mean net percentiles (5th / 50th / 95th): "
                  f"{' / '.join(number(value) for value in percentiles)}.", "",
                  "| UTC year | Events | Mean net |", "| --- | ---: | ---: |"]
        for year, item in selected["yearly"].items():
            lines.append(f"| {year} | {item['events']} | {number(item['mean'])} |")
        lines += ["", "Top five bases by event count:", "",
                  "| Base | Events | Total net |", "| --- | ---: | ---: |"]
        for item in selected["top5_bases"]:
            lines.append(f"| {item['base']} | {item['events']} | {number(item['net'])} |")
    lines += ["", "## Informational sensitivities", "",
              "These runs are informational, not used for selection or gates.", ""]
    for label, filename in (("N = 10,000 USDT", "report-info-n10000-s0.25.json"),
                            ("N = 100,000 USDT", "report-info-n100000-s0.25.json"),
                            ("slippage factor = 0.10", "report-info-n1000-s0.1.json"),
                            ("slippage factor = 0.50", "report-info-n1000-s0.5.json")):
        info = read(ROOT/filename)
        lines += [f"### {label}", "", "| Direction | L | Theta | H | n | Mean | Lower | Beats / 1000 |",
                  "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
        for cell in info["cells"]:
            lines.append(f"| {cell['direction']} | {cell['L']} | {cell['theta']} | {cell['H']} | "
                         f"{cell['n']} | {number(cell['mean'])} | {number(cell['lower'])} | {cell['beats']} |")
        lines.append("")
    began = datetime.fromisoformat(meta["wall_start_utc"])
    ended = datetime.fromisoformat(meta["wall_end_utc"])
    lines += ["## Run facts", "",
              f"Engine commit: `{report['engine_commit']}`. Snapshot manifest SHA-256: "
              f"`{report['snapshot_manifest_sha256']}`.",
              f"Gated runtime: {(ended-began).total_seconds():.1f} s. Peak memory: not measured.",
              f"Gated report SHA-256: `{hashes['report.json']}`; Markdown SHA-256: `{hashes['report.md']}`.",
              f"Replay report.json SHA-256: `{digest(replay_path)}`; replay report.md SHA-256: "
              f"`{digest(replay_md)}` (byte-identical). The replay and the informational "
              "sensitivity runs were launched by the reviewer.", "",
              "| Stage | Seconds |", "| --- | ---: |"]
    for stage, seconds in sorted(meta["stages_seconds"].items()):
        lines.append(f"| {stage} | {seconds:.2f} |")
    lines += ["", "## What this means", "",
              f"1. The development verdict is **{report['verdict']}** under the fixed N = 1,000 USDT gate.",
              f"2. The selected cell is {cell_name(report.get('selected'))}.",
              f"3. The failed gates are {', '.join(report['gates_failed']) or 'none'}.",
              "4. The displayed net results include latency, fees, slippage and funding as specified.",
              "5. This development result is final under the one-round rule; holdout remains sealed.", ""]
    DEST.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
