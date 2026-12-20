# Agent Prompt 8: close Stage 1 (docs) and build Stage 1d code (P1d)

## Review of P3: Stage 1 FAIL confirmed by the reviewer

You ran out of session time before finishing P3. The reviewer ran the rest on Oguz's machine:
- **Replay:** `runs/p3-dev-replay/` is byte-identical to `runs/p3-dev/`: `report.json` `a68f8d00320159e16b5c63760acb2487aec0492c4363c0a0f2e0a48804d75e3c`, `report.md` `20fea9be8a4a695950632faa99282863137fa3a81d6626da53bdb16019f7020c`.
- **Informational slippage runs:** `runs/p3-dev/report-info-n1000-s0.1.json` and `report-info-n1000-s0.5.json` (with `.md`, hashes and metadata files). At 0.10 all 16 cells are still negative; the best fade cell beats 388 of 1,000 seeds.
- Verdict: `Stage 1 FAIL`. Selected cell fade L=15 theta=0.05 H=15; gates failed G2 to G6.

Oguz approved **Stage 1d** (`docs/stage-1d-proposal.md`): fade on swap only, four cells, rollover entry, development screen then a mandatory holdout. Read it fully before starting.

## Hard rule for this and every later prompt: no long runs

- Do not run any command expected to take longer than about 10 minutes. No full-snapshot evaluations, no replays, no sweeps.
- No polling, sleep or wait loops.
- If a long run is needed, write the exact command line, an estimated runtime and peak RAM in your result, and stop. The reviewer launches it.

## Part A: Stage 1 close-out (docs only)

1. Check the SHA-256 of every file listed in `runs/p3-dev/hashes*.json` and `runs/p3-dev-replay/hashes.json`. If any does not match, stop and report.
2. Write `docs/stage-1-result.md` with `scripts/report_stage1.py` (extend it to read the two slippage files and the replay hashes if needed). Content as agent_prompt_7 "Report" specifies: verdict line first, the 16-cell table, selected-cell details (baseline seed percentiles, yearly, top 5 bases), the four informational tables labelled "informational, not used for selection or gates", run facts (runtime by stage from the run-metadata files, engine commit, snapshot hash, replay hashes, the note that the reviewer ran the replay and slippage runs), and the 5-line plain-language summary.

## Part B: P1d, Stage 1d code (synthetic data only)

Implement the four cells from the proposal. Do not open the real snapshot except for the one-month timing in step 4.

Mechanical clarifications (reviewer, before any 1d return; no number changes):
- **D1 Peak:** `P` is the running maximum of `high` over bars from the signal bar t through bar k-1, plus bar k's high. Bar k triggers when `close_k <= P_k * (1 - 0.03)`, where `P_k` includes bar k.
- **D2 Window:** candidates are bars whose open time lies in (open_t, open_t + 60 min]. Filled bars count as bars (C1). If a broken gap lies between t and the trigger bar, the signal produces no trade, reason `rollover_gap`.
- **D3 No trigger:** no trade, reason `no_trigger`. It still counts as a signal for the 120-minute cooldown, which runs from t (C4 unchanged).
- **D4 Entry and exit:** apply the existing `execute` drop rules with bar k in place of bar t: entry at the close of k+1 (`missing_entry` if absent), exit at the close of k+1+H, the same broken-gap, window-end, missing-exit and funding rules (C5 with close times).
- **D5 Events:** only signals that produce a trade are events. Report `no_trigger` and `rollover_gap` counts per cell next to the other drop reasons.
- **D6 Baseline:** the random draw for each event uses section 6 and C2/C8 unchanged, around the event's signal time t, with the Stage 1 immediate entry (t'+1). Exclusion distance applies to every signal of that cell, traded or not.
- **D7 Ordering and halves:** C8 event order by (signal time, inst_id); G6 halves by signal time (C6).
- **D8 Seeds:** bootstrap `20261220`; development baseline `202612200000 .. 202612200999`. The holdout range is not used in this task.

Steps:
1. Tests first, with hand-computed synthetic fixtures: peak tracking including the trigger bar's own high; trigger on the exact threshold; first-trigger wins; no trigger in 60 minutes; trigger at minute 60 versus 61; broken gap before the trigger; trigger bar followed by a missing k+1; exit crossing the development end; funding credited for the rollover trade's own entry and exit; cooldown after a no-trigger signal; theta 0.20 grid entry. Confirm the tests fail before the code exists.
2. Code: a rollover entry option in `trades` (keep the existing immediate path and its outputs byte-identical; the existing 60+ tests must still pass), and a Stage 1d mode in the evaluator: `python -m okx_pump.evaluate --stage 1d --snapshot ... --out runs/s1d-dev --n-usdt 1000`. It runs the swap side only (skip all spot eligibility and signal work), uses the D8 seeds, writes `report.json`/`report.md` with the 4-cell table and the 1d gate verdict, and keeps run metadata in a separate file so a replay compares byte for byte. It refuses bars at or after 2023-06-01 as before.
3. A synthetic end-to-end test of `--stage 1d` that checks selection and the gate verdict on a fixture where the answer is known.
4. Timing: run `--stage 1d` on **one real development month** only (for example 2022-05), to a scratch directory that is gitignored, and project the full run. Do not report or look at any return from it; report only stage timings and peak RAM. If one month takes more than 10 minutes, stop it and report.
5. `python -m pytest tests/ -q` passes; commit the code, tests, `docs/stage-1-result.md` and docs updates.

## Handoff

`docs/coding_task/agent_result_8.md`, under 6 KB:
- Part A: the hash check result and the stage-1-result commit;
- Part B: tests added and passing counts, the commit, the one-month timing, the projected full-run time and RAM, and the exact command for the reviewer to launch;
- what you did not verify.

Update `task_state.md` (Stage 1 FAIL recorded; Stage 1d approved; next step: reviewer launches the 1d development run).
