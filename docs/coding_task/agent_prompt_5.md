# Agent Prompt 5: P2, the evaluation engine on synthetic fixtures

## Review of agent_result_4: PASS

Tests 41 passed. The reviewer checked independently:
- both v2 manifests hash to `b350b8929f450ed974efe49881f05a548d133fb1aeac81fc5b81cff3c9637300`;
- a month-by-month recount from v2 bars gives 113,426,870 swap minutes, 1,781,631 with no spot candidate and 0 with several, matching your counts exactly;
- the no-pair minutes are MNBTC, TESTD and TESTE (544,979 each), then LEND and BTTOLD;
- three GRT-USDT rows recomputed from the raw ZIP as `vol * (high + low + close) / 3` equal v2 `quote_volume` exactly.

Two small notes for later reports:
- Put the commit hashes in the handoff ("see git history" is not enough).
- The spot REST sample had two empty days (ZEN, SPK in 2020), so 2020 has one usable day. That was acceptable here, but say so when a sample falls short of its quota.

**The snapshot for P3 is v2** (`data/snapshots/stage-0-dev-v2/`). Gated N stays 1,000 USDT.

## Task P2: build the engine; synthetic data only

Read SPEC sections 2 to 9a in full. Section 9a (clarifications C1 to C10, committed by the reviewer) settles the mechanics; follow it exactly.

### Hard limits

- **Do not run any signal, trade or metric code on the real snapshot.** No real signal counts, no real returns. P3 needs the reviewer's authorization. You may write the snapshot loader and test it on a tiny synthetic Parquet tree in the v2 layout (`spot_candles/month=.../`, `swap_candles/...`, `spot_pair.parquet`, `funding.parquet`).
- The evaluator refuses any bar with open time >= 2023-06-01 00:00 UTC (SPEC section 9), checked on load independently of the snapshot. Test it.
- Tests first for every formula. Commit only after a passing `python -m pytest tests/ -q`.

### Modules (package `okx_pump`, suggested names)

1. `bars`: per-instrument minute series with the gap-fill and broken-gap rules (C1, C3).
2. `eligibility`: history, 24-hour and `q_L / L` liquidity at 10 * N, and the 60-minute gap rule. N is a parameter. Swaps use the spot pair's quote volume per A3 and `spot_pair.parquet`.
3. `signal`: `r_L`, the surge on `q_L` (spot) or `c_L` (swap), `B_L` (C2), theta and cooldown (C4), across the 16-cell grid.
4. `trades`: entry and exit (including the exit after a broken gap), slippage, fees, funding and drops (C5), and window limits (C6).
5. `metrics`: n, mean, median, total, hit rate, concurrency (C10), base concentration (C9), and the day-block bootstrap (C7).
6. `baseline`: random-entry placement and the per-seed scores (C8). Make it vectorized enough for 1,000 seeds.
7. `selection`: the tie-break order, gates G1 to G6, and the verdict string.
8. `evaluate`: the CLI `python -m okx_pump.evaluate --snapshot <dir> --out <dir> --n-usdt 1000`. It writes a deterministic `report.json` (sorted keys, fixed float formatting) and `report.md`, plus their SHA-256. Informational runs (N 10,000 and 100,000; slippage factors 0.10 and 0.50) are flags that write separate files and never affect selection.

### Tests (hand-computed fixtures, at least one per item)

- Signal fires and does not fire around theta and around the 5x surge.
- `B_L` with a skipped gap window, and with no windows left.
- Cooldown suppression without a restart.
- Gap fill of at most 5 minutes versus a broken gap at 6 minutes; the forced exit after a gap.
- Slippage floor versus the range term, for long and short.
- Fees per venue, and funding in and out of (entry, exit].
- A missing nominal slot drops an event; an off-grid record is credited.
- The swap eligibility using the spot pair, and the ineligible case with no pair.
- Bootstrap on a 3-day fixture, against a hand calculation with the same rng calls.
- Random placement that excludes minutes within 120 minutes of a signal, with a fixed seed.
- Each selection tie-break; each gate failing alone.
- The holdout refusal; deterministic report bytes on rerun.

### Performance estimate

Build a synthetic dataset similar in shape to one development month (about 500 spot and 150 swap instruments, about 43,000 minutes each, random-walk prices). Time the full pipeline on it, including 1,000 baseline seeds, and extrapolate to P3 (about 41 spot months). If the projection exceeds 6 hours, optimize before handing off, and report both timings.

### Handoff

Write `docs/coding_task/agent_result_5.md`, under 6 KB. Include:
- commit hashes and the exact test summary;
- the module list with the clarification each module implements;
- the synthetic timing and the P3 projection;
- any place where SPEC or C1 to C10 was ambiguous to you, and what you chose there (flag it; do not silently decide);
- what you did not verify.

Update `task_state.md`.
