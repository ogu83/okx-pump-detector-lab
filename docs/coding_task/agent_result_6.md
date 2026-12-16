# Agent result 6: P2b engine fixes

Implementation commit: `c5da27c`. `python -m pytest tests/ -q`: **60 passed**. No signal, trade, metric or timing code was run on the real snapshot.

## F1: C5 slot boundaries

`funding_credit` now receives entry and exit **bar close** times. A record in `[slot, slot+60s]` is dated at the nominal slot; other records retain their recorded time. The same close-time convention is used for event timestamps and cell-window limits.

| Case, late record at slot + 11 s | Expected short credit | Fixed code |
| --- | ---: | ---: |
| A: exit bar opens slot - 1 min; closes slot | 0.001 | 0.001 |
| B: exit bar opens slot; closes slot + 1 min | 0.001 | 0.001 |
| C: entry bar opens slot - 1 min; closes slot | 0 | 0 |

An off-grid record is credited at its own time; it does not substitute for a missing nominal slot. Both cases have dedicated tests.

## F2: vectorized trades and gap fill

`trade_arrays` computes the net and exact drop reason for every potential signal minute once per instrument, H, direction and slippage factor. It covers missing entry, scheduled window end, missing exit, gap-forced exit, funding gap, fees and slippage. `execute` remains the scalar reference for emitted events. The baseline slices the projected arrays; per-seed RNG state is streamed across months in event order, so candidate-return arrays do not accumulate over the whole development window. `fill_gaps` now scatters observed bars and short-gap fills into arrays without a Python loop over all rows.

Equivalence fixture: **602 minute positions** with a two-minute fill, an eight-minute broken gap, late/missing/off-grid funding and a window end. Spot long and swap short, H = 15 and 60, each with and without a window end: **4,816 comparisons**, **4,306 valid trades**. All drop reasons matched the scalar `execute`; maximum absolute net difference **0** (required tolerance 1e-12). The remaining cases exercised `missing_entry` (16), `window_end` (194), `missing_exit` (150) and `funding_gap` (150). The gap-fill arrays also matched the row-wise reference field by field.

## F3: fade end to end

A synthetic v2 Parquet tree fired a swap fade signal before 08:00, entered at 07:58 close and exited after a late 08:00:11 funding record. A second signal crossed an unrecorded 16:00 slot and was dropped. A third surge during a missing spot-pair interval was ineligible. For the L=5, theta=0.05, H=15 fade cell: **1 event**, **1 funding-gap drop**, net **-0.002002002002...**, hand-computed as `1 - 1.001 / 0.999 - 0.001 + 0.001`.

## Realistic synthetic timing

The one-month tree has 500 spot and 150 swap IDs, 43,000 minutes each, **2,000 injected surges per product**, 187 gapped instrument-days (about 0.96% of 19,500), and funding records 0-30 s late. Active cells emitted 1,999 spot and 2,000 swap events per H. Full pipeline, including 1,000 baseline seeds: **142.88 s**.

| Stage | Spot s | Swap s | Shared s |
| --- | ---: | ---: | ---: |
| Load | - | - | 5.62 |
| Eligibility and signals | 64.95 | 27.94 | - |
| Scalar event trades | 0.06 | 0.13 | - |
| Baseline projection | 9.90 | 8.86 | - |
| Seed draws and scores | 11.39 | 12.33 | - |
| Bootstrap and metrics | 0.24 | 0.27 | - |

Projection formula: `3 * 41 * load + 41 * spot stages + 21 * swap stages`, counting previous/current/next-month reloads and conservatively charging the full load to all 41 months. Result **5,280 s (1.47 h)**, below six hours. The detailed ignored timing file is `data/synthetic/p2b-month/timing.json`.

No remaining SPEC ambiguity was identified after the C5 clarification. Not verified: real snapshot signals or returns, real baseline or verdict, holdout, and actual full-development runtime. P3 still requires reviewer authorization.
