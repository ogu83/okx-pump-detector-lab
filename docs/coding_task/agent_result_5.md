# Agent result 5: P2 synthetic evaluation engine

Implementation commits: `fb6f9e5` (engine and fixtures); final exact-time baseline correction follows. Tests: `python -m pytest tests/ -q` -> **55 passed**. All signal, trade, baseline and metric execution in P2 used hand-built fixtures or `data/synthetic/p2-month/`. The real v2 snapshot was never passed to the evaluator.

## Modules and clarifications

| Module | Mechanics |
| --- | --- |
| `bars` | C1 real and <=5-minute filled bars; C3 broken gaps; independent holdout refusal |
| `loader` | v2 Parquet columns, funding and spot-pair table; previous/current/next-month context; independent holdout check on every loaded bar |
| `eligibility` | Seven-day history, 24-hour and signal-window quote liquidity scaled by N, 60-minute gap rule; A3 same-base spot-pair liquidity for swaps; C3 |
| `signal` | `r_L`, `q_L` or swap `c_L`, exact-time prior non-overlapping median windows C2 (including broken-gap alignment), theta, 5x surge and cooldown C4 |
| `trades` | Delayed entry, scheduled or broken-gap exit, adverse slippage, taker fees, funding interval and missing-slot drops C5, cell-window end C6 |
| `metrics` | Net summary, UTC-day bootstrap C7, base concentration C9 and open-event concurrency C10 |
| `baseline` | Ordered valid-minute candidates, 120-minute signal exclusion, per-seed draws/scores/drops C8 |
| `selection` | Exact tie-break and G1-G6 |
| `evaluate` | 16 cells, monthly overlap, gated N=1,000 CLI, separate informational files, deterministic JSON/Markdown and SHA-256 |

The test fixtures cover the 5x and theta boundaries, skipped/no baseline windows, 120-minute cooldown without restart, five-minute fill versus six-minute break, forced gap exit, slippage floor/range, both venue fees, funding boundaries/missing slot/off-grid credit, swap spot-pair presence, three-day bootstrap against the same RNG calls, random exclusion/drops, all tie-breaks and gates, holdout refusal, and report byte replay.

## Synthetic timing

The generated one-month tree has 500 spot IDs, 150 swap IDs and 43,000 minutes per ID (27.95 million bars), with random-walk prices and ten injected spot surges. Final full load, 16 cells, metrics and 1,000 baseline seeds took **96.69 s** after the complete-grid loader fast path, monthly batching and exact-time baseline fix. The earlier unoptimized run was interrupted during per-row gap scanning; a pre-batch version completed in **119.68 s**. A simple 41-month extrapolation is **3,964 s (1.10 h)**; allowing roughly three monthly context loads is **11,893 s (3.30 h)**, below six hours. The timing file is ignored under `data/synthetic/p2-month/timing.json`. Synthetic swap cells emitted no events, so this projection does not stress swap trade/funding or a high-event baseline; actual P3 time may differ.

## Clarifications I had to interpret

- C5: an off-grid funding record is included in the rate sum, but a nominal slot still needs a record in its `[slot, slot+60s]` assessment window. An event with a missing nominal record is dropped even if an off-grid record exists later.
- C6: a signal whose scheduled `t+1+H` exit reaches the cell end is dropped even if a hypothetical broken-gap exit would have occurred earlier.
- C8: "at least 120 minutes away" includes exactly 120 minutes; closer candidates are excluded. Invalid funding or missing entry/exit candidates are removed before the seeded draw.

Not verified: any real signal count, real return, real baseline, real verdict, holdout data, or a full multi-month performance run. P3 requires reviewer authorization.
