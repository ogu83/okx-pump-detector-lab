# Stage 1d FAIL | fade, L=15, theta=0.20, H=15, immediate entry | failed gates: G2, G3, G5, G6

Single development round of the approved Stage 1d proposal (`docs/stage-1d-proposal.md`), run by the reviewer on 2026-12-20 at engine commit `2f93192`, snapshot manifest `b350b892...637300`, N = 1,000 USDT, slippage factor 0.25. The verdict is final; the holdout stays sealed.

## Four cells

| Entry | Theta | n | Mean net | Median | Hit rate | Lower bound | Beats / 1000 | Half means | no_trigger | funding_gap |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| immediate | 0.10 | 1491 | -1.046% | -0.602% | 0.436 | -1.516% | 0 | -1.240% / -0.669% | 0 | 16 |
| rollover | 0.10 | 1443 | -0.918% | -0.452% | 0.446 | -1.372% | 0 | -1.255% / -0.243% | 46 | 18 |
| immediate | 0.20 | 237 | -0.053% | +0.660% | 0.540 | -1.339% | 983 | -0.304% / +0.584% | 0 | 4 |
| rollover | 0.20 | 233 | -0.788% | -0.204% | 0.489 | -2.218% | 0 | -0.883% / -0.543% | 5 | 3 |

Selection (highest bootstrap lower bound among n >= 200) picked immediate, theta 0.20. It passes G1 (n >= 200) and G4 (beats 983 >= 951) but fails G2 (mean < 0), G3 (lower bound < 0), G5 (total < 0) and G6 (first half negative).

## Checks

- Replay byte-identical: `report.json` `ca16daa59de4b86ff7b8c2cd971499540944574bd04428a2ea4c826f423082a3`, `report.md` `add66e02f297d07fa83e2dd956326e9f246387534a57a7194eaa321644b3d477`.
- The immediate theta 0.10 cell is the same trade as Stage 1 cell fade L=15 theta=0.10 H=15 and reproduces it exactly: n 1,491, mean -0.0104645641908, median, hit rate and drop counts identical (only the seed-dependent bootstrap and baseline differ).
- Reviewer reference for the rollover trigger (D1 to D4) on random synthetic series: 119,960 signal minutes, 0 mismatches, every drop reason exercised.
- Runtime 30.5 minutes; peak working set 12.9 GB (the agent's 7-minute, 6.5 GB projection loaded one month without its neighbours).

## What this means

1. Waiting for the price to roll over 3% from its peak did not help: it improved the 10% cell slightly and made the 20% cell clearly worse.
2. The only near miss was shorting 20%+ pumps immediately: positive median and 54% hit rate, but the mean is still negative after costs, and 237 events cannot carry a positive lower bound.
3. That near miss is one of four cells chosen after seeing Stage 1, so it is not evidence of an edge; by the approved rules it is final and is not re-tuned.
4. Across Stage 1 (16 cells) and Stage 1d (4 cells), no way of trading OKX pumps one minute late, after taker fees, slippage and funding, produced a positive mean.
5. The pump detector lab closes here unless Oguz approves a new, separately pre-registered idea.
