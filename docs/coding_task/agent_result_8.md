# Agent Result 8: P1d, Stage 1d code (P3 Stage 1 close-out done)

## Part A: Stage 1 close-out

- **Hash check:** every file listed in `runs/p3-dev/hashes*.json` (gated hashes.json, the four informational hashes) and `runs/p3-dev-replay/hashes.json` matched its recorded SHA-256. Result: 14 of 14 OK, no mismatch.
- **Report:** `docs/stage-1-result.md` was written by `scripts/report_stage1.py`. I extended the script's "Run facts" section to print the replay hashes explicitly and note that the reviewer (not the agent) launched the replay and the informational sensitivity runs. The four informational tables (N 10k, N 100k, slippage 0.10, 0.50) each carry the "informational, not used for selection or gates" label. Verdict line first: `Stage 1 FAIL`, selected cell fade L=15 theta=0.05 H=15, failed gates G2, G3, G4, G5, G6. Committed.

## Part B: P1d code

**Tests first (all hand-computed synthetic fixtures), added in `tests/test_stage1d.py`:** peak tracking including the trigger bar's own high; trigger on the exact threshold (`close <= P*(1-d)`); first trigger wins; no trigger in 60 minutes; trigger at minute 60 vs minute 61; broken gap before the trigger -> `rollover_gap`; trigger bar followed by a missing k+1 -> `missing_entry`; exit crossing the development end -> `window_end`; funding credited for the rollover trade's own entry/exit; rollover short net roundtrip; plus an end-to-end `--stage 1d` fixture with a known answer (selection and gate verdict) and a byte-replay determinism test. These tests were written and confirmed failing against the pre-existing code before the implementation was added.

**Code:**
- `src/okx_pump/trades.py`: extracted the shared fill logic into `_fill_from_entry`; `execute` now delegates to it and is byte-identical to before (all 60 prior tests pass unchanged). Added `rollover_trigger` (D1/D2: running peak high over bars t..k, trigger when `close_k <= P_k*(1-d)`, `P_k` includes bar k, window `(t, t+60]`, broken gap -> `rollover_gap`) and `execute_rollover` (D3/D4: no trigger -> `no_trigger`, else apply the same `execute` drop rules with bar k in place of t). Frozen `ROLLOVER_D = 0.03`, `ROLLOVER_WINDOW_MINUTES = 60`.
- `src/okx_pump/evaluate_1d.py` (new): `--stage 1d` mode. Swap side only; skips spot eligibility/signal work. Four cells (theta 0.10/0.20 x entry immediate/rollover), L=H=15; D8 seeds (bootstrap `20261220`, development baseline `202612200000..202612200999`); D6 baseline around the signal time; D7 event order by (signal_time, inst_id) and G6 halves by signal time. Reports `no_trigger`/`rollover_gap` counts per cell. Writes `report.json`/`report.md` (4-cell table + 1d gate verdict), and keeps timings/peak RSS in a separate `run-metadata.json` so a replay compares byte for byte. Refuses holdout bars via `load_snapshot`'s existing `assert_development` guard (unchanged).
- `src/okx_pump/evaluate.py`: added `--stage 1d` (and `--months`, for the timing run); the Stage 1 code path is unchanged otherwise. `--stage 1d` has no informational sensitivities (rejected by the parser).
- Stage 1d reuses the existing Stage 1 gates (`choose_cell`, `gate_failures`) unchanged, with `entry` added to the selected-cell identity.

**Tests:** `python -m pytest tests/ -q` -> **75 passed** (62 prior + 13 new).

## Timing (Part B step 4, one real development month each, to a gitignored scratch dir)

Command used (one month only): `python -m okx_pump.evaluate --stage 1d --snapshot data/snapshots/stage-0-dev-v2 --out runs/s1d-timing-scratch --months 2022-05` (and `--months 2021-11` as a second sample). No return was read or reported.

- 2022-05: 19.4 s wall, peak working set 6.31 GB (load includes the 3-month context: prev/current/next).
- 2021-11: 15.0 s wall, peak working set 5.63 GB.

The snapshot holds 22 swap months (2021-08..2023-05). **Projected full run:** 22 x ~18 s ~= 7 minutes, peak RSS ~6.5 GB. Well under 10 minutes, but the hard rule says the reviewer launches it.

## Exact command for the reviewer to launch

```
python -m okx_pump.evaluate --stage 1d --snapshot data/snapshots/stage-0-dev-v2 --out runs/s1d-dev --n-usdt 1000
```

Then the byte-for-byte replay into a second directory (timestamps live in `run-metadata.json`, hashes in `hashes.json`).

## What I did not verify

- The full 22-month Stage 1d development run itself (forbidden by the no-long-runs rule; projection ~7 min, ~6.5 GB).
- Its offline replay.
- No return from any `--stage 1d` real-data run was read or recorded; the one-month runs were timing only.

## Commits

- Stage 1 close-out and docs (`docs/stage-1-result.md`, `scripts/report_stage1.py`).
- P1d code and tests (`trades.py`, `evaluate_1d.py`, `evaluate.py`, `metrics.py`, `tests/test_stage1d.py`), plus the `task_state.md` update.
