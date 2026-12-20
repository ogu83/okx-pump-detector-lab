# Stage 1d proposal: fade v2 (short big pumps after they roll over)

**Status: APPROVED as written by Oguz 2026-12-20.** Written by the reviewer 2026-12-20, after the Stage 1 verdict and before any 1d return was computed. Every number below is frozen. Mechanical clarifications (D1 to D8) are in `docs/coding_task/agent_prompt_8.md`; they change no number.

## Why a 1d, and the honesty problem

Stage 1 failed (all 16 cells negative, selected cell beats 0 of 1,000 seeds). The fade side came closest: at slippage 0.10 its hit rate reached 50 to 53%, and the theta = 10% fades did best (one cell beat 388 of 1,000 seeds). Stage 1d tests one narrower idea suggested by that: **short only big pumps, and only after the price has started to fall from its peak**, instead of shorting into the rise.

That idea comes from looking at the development results, so a development pass alone would prove little: we would be testing a hypothesis on the data that suggested it. Therefore:
- the development run is a **screen** only;
- the **holdout run is mandatory and decisive**. Stage 1d passes only if the selected cell also passes the holdout gate. The holdout ([2023-06-01, 2026-12-01)) has never been fetched or seen;
- one development round and one holdout shot; no re-tuning after either.

## Hypothesis

H1d: On OKX USDT perpetual swaps, after a large minute-level pump, shorting once the price has fallen a fixed amount from its post-signal peak earns a positive mean net return per event after taker fees, slippage, funding and a one-minute reaction delay, better than random entries on the same instruments.

## What stays exactly as in SPEC.md

Data, universe and eligibility (sections 1, 2 and A1 to A3, N = 1,000 USDT), the pump signal definition and its 5x volume test (section 3), the 120-minute cooldown, the slippage formula with factor 0.25, taker fees, funding, the gap rules, clarifications C1 to C10, metrics, the bootstrap, the random baseline method, the selection rule and gates G1 to G6. **Costs are not eased:** no maker fills and no lower slippage in the gated run.

## What changes

Fade on swap only (continuation is closed). Four cells:

| Cell | L | theta | Entry rule | H |
|---|---|---|---|---|
| 1 | 15 | 0.10 | immediate (Stage 1 rule: close of bar t+1) | 15 |
| 2 | 15 | 0.10 | rollover, d = 0.03 | 15 |
| 3 | 15 | 0.20 | immediate | 15 |
| 4 | 15 | 0.20 | rollover, d = 0.03 | 15 |

**Rollover entry:** after a signal at bar t, track the running peak `P = max(high)` over bars t, t+1, ... . The trigger is the first bar k in (t, t+60] whose close is at or below `P * (1 - d)`. Entry is at the close of bar k+1 (the same one-minute reaction as Stage 1), exit at the close of bar k+1+H. If no bar triggers within 60 minutes, no trade. The cooldown still runs from the signal time t.

**Random baseline for rollover cells:** each event draws its random entry minute exactly as in section 6 (same window, eligibility and exclusion rules); only the real event's entry time differs. Cells 1 and 3 reuse the Stage 1 baseline method unchanged.

**Seeds (new, so no Stage 1 draw is reused):** bootstrap `20261220`; development baseline `202612200000 .. 202612200999`; holdout baseline `202612201000 .. 202612201999`.

## Gates

- **Development screen:** select among the 4 cells by the section 7 rule; the selected cell must pass G1 to G6 unchanged. If not: `Stage 1d FAIL`, final.
- **Holdout (only after a development pass and Oguz's separate authorization to fetch the holdout):** the selected cell, unchanged, must have n >= 100, mean net > 0, bootstrap lower bound > 0, beats at least 951 of 1,000 holdout seeds, and G5. If not: `Stage 1d FAIL`, final.
- A 1d pass leads to a Stage 2 spec (live recording and paper trading); it never leads to live trading directly.

## Informational only, never used for selection or gates

Slippage 0.10 and 0.50; maximum adverse excursion per event (squeeze risk); the share of signals with no rollover trigger; the event count per year.

## Work plan (agent writes code, reviewer runs long jobs)

1. P1d (agent): rollover entry in `trades`, theta 0.20 in the grid, a 1d evaluator mode for the four cells, synthetic hand-computed tests for the trigger (peak tracking, threshold hit on the close, no trigger in 60 minutes, interaction with gaps and the development end). Includes a timing estimate on one month. No full runs.
2. Reviewer: an independent reference check of the rollover trigger on synthetic data, then the development run (swap only, about 1 to 1.5 hours based on Stage 1 stage timings) and its replay.
3. If the development screen passes, Oguz decides on the holdout fetch; the holdout fetch and scoring follow their own prompt.
