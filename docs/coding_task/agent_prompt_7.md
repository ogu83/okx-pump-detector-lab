# Agent Prompt 7: P3, the single development run

## Review of agent_result_6: PASS. P3 is authorized.

Tests 60 passed. The reviewer read the new `funding_credit`, `trade_arrays`, `BaselineAccumulator` and `month_pass`. The month-streamed seed draws keep the C8 order: months split events by signal time, and each month's events are sorted. The reviewer also wrote an independent trade reference from SPEC sections 1 and 4 and C5, walking bar by bar, and compared it with `trade_arrays` at every minute of a random fixture. The fixture had 6,180 minutes, 30 broken gaps, late, missing and off-grid funding, and a window end; it covered spot long and swap short, H 15 and 60. The result: 24,720 comparisons, 23,601 valid trades, 0 validity mismatches, maximum net difference 1.7e-18. F1, F2 and F3 are closed.

## Task P3

Run the fixed evaluation once on the real development snapshot v2, replay it offline, run the informational sensitivities, and report. **This is the one development round (SPEC section 7). Its verdict is final.**

### Rules for this run

- **Inputs:**
  - snapshot `data/snapshots/stage-0-dev-v2/`; check its manifest SHA-256 `b350b8929f450ed974efe49881f05a548d133fb1aeac81fc5b81cff3c9637300` before starting;
  - engine at a committed HEAD with a clean tree;
  - gated N = 1,000 USDT, slippage factor 0.25.
- **No parameter, rule or code change after any real output is visible.** If the run crashes:
  - fix only the crash, with a test that reproduces it on synthetic data;
  - commit the fix and rerun from scratch;
  - report the crash, the fix and the commit.

  Never alter any formula, threshold, window or tie-break, and never filter instruments beyond what SPEC and the amendments say.
- Holdout stays sealed: nothing at or after 2023-06-01 is fetched or read.
- Output to `runs/p3-dev/` (gitignored; check that it is ignored before running). Record in `report.json`:
  - the engine commit hash;
  - the snapshot manifest hash;
  - start and end times.

### Steps

1. Gated run: `python -m okx_pump.evaluate --snapshot data/snapshots/stage-0-dev-v2 --out runs/p3-dev --n-usdt 1000`. Then run the informational sensitivities: N 10,000 and 100,000, and slippage factors 0.10 and 0.50, as separate files.
2. Offline replay of the gated run into `runs/p3-dev-replay/`. `report.json` and `report.md` must be byte-identical (compare the SHA-256 values; run metadata such as timestamps goes in a separate file so it does not break the comparison).
3. Commit only code (if a crash fix was needed) and the docs below, after a passing pytest.

### Report (`docs/stage-1-result.md`, committed)

- **Verdict line first:** `Stage 1 PASS` or `Stage 1 FAIL`, the selected cell, and the gates failed.
- **The 16-cell table**, with these columns:
  - n, mean, median, total;
  - hit rate;
  - bootstrap lower bound;
  - beats out of 1,000;
  - top-base share and the top base;
  - half means;
  - maximum concurrency;
  - dropped counts by reason (missing entry, window end, missing exit, funding gap) and baseline events with no valid draw.
- For the selected cell, or the highest-ranked cell with n >= 200 if none passed:
  - the baseline seed means as 5th, 50th and 95th percentiles;
  - events and mean net by UTC year;
  - the top 5 bases by event count, with their net.
- **The informational tables** (same columns, fewer is fine), each labelled "informational, not used for selection or gates".
- **Run facts:**
  - runtime by stage;
  - peak memory if measured;
  - the engine commit and snapshot hash;
  - the replay hashes.
- **Plain language:** a 5-line summary of what the result means for the question "can early pump detection profit after fees, slippage and latency on OKX".

### Handoff

`docs/coding_task/agent_result_7.md`, under 6 KB: the verdict, the selected cell and its gate values, the replay hashes, the runtime, any crash and fix, and what you did not verify. Update `task_state.md`.
