# Task State

## Current task
Stage 1d closed as FAIL (docs/stage-1d-result.md). Pump detector lab closed; next decision (publish, new idea) is Oguz's.

## Done
- [x] 2026-12-20: Stage 1d development run by the reviewer: Stage 1d FAIL. Selected immediate theta 0.20 (n 237, mean -0.053%, beats 983) failed G2, G3, G5, G6; rollover cells worse or barely better. Replay byte-identical (ca16daa5... / add66e02...); immediate theta 0.10 reproduced the Stage 1 cell exactly. Final; holdout stays sealed.
- [x] 2026-12-20: P1d reviewed PASS (75 tests; reviewer rollover reference 119,960 comparisons, 0 mismatches). Agent timing projection was low (one month loaded without neighbours): actual 30.5 min, 12.9 GB.
- [x] 2026-12-20: P1d committed. Stage 1 close-out: all hashes in runs/p3-dev/hashes*.json and the replay hashes verified; docs/stage-1-result.md written by the extended scripts/report_stage1.py (replay hash + reviewer-launched note added). Stage 1d code: rollover entry in `trades` (immediate path byte-identical; 75 tests pass), `evaluate_1d.py` (`--stage 1d`, swap-only fade, 4 cells, D8 seeds, replay-clean report/hashes/run-metadata split), synthetic end-to-end test with a known answer. One-month timing (2022-05 and 2021-11): ~15-20 s per swap month, ~6.3 GB peak working set; full 22-month swap run projected well under 10 minutes.
- [x] 2026-12-20: Oguz approved Stage 1d as written (fade on swap only, 4 cells, rollover entry d=0.03, development screen then mandatory holdout). Reviewer wrote agent_prompt_8 (Stage 1 docs close-out and P1d code, with clarifications D1 to D8 and a no-long-runs rule).
- [x] 2026-12-20: reviewer ran the offline replay of the gated run: report.json a68f8d00...75e3c and report.md 20fea9be...7020c byte-identical. Informational slippage 0.10: all 16 cells still negative (best fade cell beats 388/1000). Slippage 0.50 run launched by the reviewer.
- [x] 2026-12-17: P3 gated development run: Stage 1 FAIL. Selected fade L=15 theta=0.05 H=15, n=7,289, mean -0.00715, lower bound -0.00879, beats 0/1000; G2 to G6 failed; all 16 cells negative. Agent session ended before the replay and slippage runs.
- [x] 2026-12-16: P2b reviewed PASS (60 tests). Reviewer independent trade reference matched trade_arrays on 24,720 comparisons (0 validity mismatches, max diff 1.7e-18). P3 authorized by the reviewer per SPEC section 10.
- [x] 2026-12-16: P2b F1-F3 committed as c5da27c. Tests: 60 passed. Vectorized trades matched the scalar reference on 4,816 minute/configuration cases. Realistic synthetic month: 142.88 s; context-adjusted P3 projection 1.47 h. No real snapshot evaluated.
- [x] 2026-12-16: P2 reviewed NOT READY (55 tests). Reviewer reproduced C5 boundary errors (3 of 3 cases wrong) and timed the baseline at 0.38 s per event per cell. C5 sharpened in SPEC (close times, records dated at their slot).
- [x] 2026-12-16: P2 engine committed as fb6f9e5 and exact-time baseline correction as a3d17e0. Synthetic-only tests: 55 passed. One-month 650-ID, 43,000-minute benchmark: 96.69 s with 1,000 baseline seeds; context-adjusted 41-month projection 3.30 h. No real snapshot evaluated.
- [x] 2026-12-16: reviewer added SPEC section 9a clarifications C1 to C10 (mechanics only, no number changed), before any signal or return.
- [x] 2026-12-16: P1c reviewed PASS (41 tests; v2 manifest b350b892...637300 replayed; reviewer recount of no-pair swap minutes 1,781,631 exact; spot quote volume hand-checked).
- [x] 2026-12-16: P1c v2 snapshot and offline replay matched across 69 files (manifest b350b8929f450ed974efe49881f05a548d133fb1aeac81fc5b81cff3c9637300). Null spot quote and swap contracts were both zero; 10 spot and 5 swap REST samples verified. Handoff in agent_result_4.md.
- [x] 2026-12-16: P1c A3 builder, minute-presence pairer, verifier and synthetic tests implemented in 56b4272; 40 tests pass. Full raw build and replay are in progress.
- [x] 2026-12-16: Oguz approved Amendment A3 (no ctVal; swap surge on contracts; swap liquidity from same-base spot quote volume).
- [x] 2026-12-16: P1b reviewed PASS as a correct stop (ctVal rule 60/84; reviewer reproduced the BTC tenfold miss).
- [x] 2026-12-16: P1b verified all 2,414 raw ZIP hashes, pinned one public SWAP instruments response, checked 10 listed swaps against REST (995/995 nonzero minutes), and evaluated the frozen turnover-ratio rule on all 84 listed swaps with spot overlap (60 hits, 24 misses). No rule qualifies, so stopped before v2 build per A2.
- [x] 2026-12-16: Oguz approved Amendment A2 (typical-price quote volume; swap ctVal published or inferred with a zero-miss rule).
- [x] 2026-12-16: P1 reviewed PASS on acquisition and pinning (32 tests; manifest f7dad6b5...a032ab replayed). Reviewer float check: archive OHLC matches REST 200/200; swap snapshot volume columns are null and must be rebuilt.
- [x] 2026-12-15: Oguz approved SPEC.md with Amendment A1 and N = 1,000 USDT.
- [x] 2026-12-15: P0 reviewed PASS (20 tests; guard verified; reviewer probes found allspot bundles from 2020-01-02 and allswap from 2021-09-01; Amendment A1 drafted).
- [x] 2026-12-15: repo created, IDEA.md, CLAUDE.md, SPEC.md draft (reviewer).

## Next step
None in the pipeline. Oguz decides whether to publish the repo (as with okx-jev-trading-lab) or pre-register a new idea.

## Blockers / open decisions
- None.

## Notes
- Development [2020-01-01, 2023-06-01); holdout [2023-06-01, 2026-12-01) is not fetched until authorized (windows decided by Oguz 2026-12-15).

## P0 progress
- Baseline committed as 5c99f63. Python 3.11 environment created, and the first guard and universe tests failed on the missing modules as expected.
- Guard and universe tests passed before the first OKX data probe. Discovery records API responses and request bounds under ignored data/discovery/.
- Observed 300-row candle pages and a 2020 REST reach for five samples. Two dated ZIPs were downloaded, hashed and reused from cache. The March funding ZIP and archive catalog show funding is unavailable for parts of development. XCH trade aggregation agreed exactly on all 1,432 traded minutes.
- Completed candle boundaries and bulk catalog checks. The public archive catalog lists older files than the landing page advertises. Reported the observed costs and limits in docs/data-discovery.md.
- Committed the approved SPEC and reviewer prompt. The catalog listed 1,246 spot candle, 638 swap candle and 530 swap funding files. Free disk exceeded three times the 20.28 GB archive estimate. Downloads are in progress with hash-based resume.
- The first spot file uses legacy vol_ccy for quote volume, verified against REST on 515 nonzero minutes. The first swap file omits both currency-volume fields, and the sampled swap OHLC differs frequently from REST. The builder records missing volumes as null and preserves archive OHLC.
- The four-file pilot rebuilt identically across nine output files. The raw catalog marks 108 missing funding bundles from 2021-10-01 through 2022-01-16. The development build now follows verified manifest checkpoints during acquisition. The final snapshot waits for a complete, stable raw manifest.
- Acquisition completed with 2,414 pinned ZIPs totaling 20,257,330,604 bytes. All scheduled candle ZIPs were available. The 108 funding gaps came from the catalog, and the CDN served every listed file. The primary build and independent offline replay are running.
- Primary snapshot manifest SHA-256 is f7dad6b5c1cdf6d68748f38c977e6408a6b53acde634a182047f59ccca1032ab. All 113,426,870 swap bars lack both currency-volume fields. Spot quote volume is present through 2021-08-31 15:59 UTC and missing in all 463,480,909 rows from 16:00 UTC through the development cutoff. Retained nulls for review. Full replay and REST checks are pending.
- The primary verifier rehashed all 2,414 ZIPs. Current listTime can postdate archive bars under the same live ID, so the seeded comparison uses exact archive/live ID membership for all years.
- Completed P1 acquisition, build and verification. The offline replay matched all 68 files. REST matched 2,880 of 25,920 shared minutes exactly on OHLC and both volumes. Funding coverage uses the published one-minute assessment window while preserving source timestamps.
