# SPEC: OKX Pump Detector Lab

**Status: APPROVED by Oguz 2026-12-15, including Amendment A1 and N = 1,000 USDT; Amendments A2 (volume definitions) and A3 (swap volume from spot) approved by Oguz 2026-12-16.** Written by the reviewer 2026-12-15. Section 1 windows and universe may be amended once, after the P0 data discovery, on feasibility grounds only (data availability, fetch time, storage). Every other number is fixed now and may not change after any event return is computed.

## 0. Hypothesis

H1: On OKX, a minute-level price-and-volume surge (binancePump-style signal) is followed by a move large enough that a trader who reacts one minute late, pays taker fees and realistic slippage, still earns a positive mean return per event, better than random entries on the same instruments.

Two directions are tested: **continuation** (go long after a pump) and **fade** (short the perpetual after a pump). Dump signals are out of scope.

## 1. Data and windows

| Item | Value |
|---|---|
| Venue | OKX, public unsigned endpoints and public archives only |
| Instruments | USDT spot pairs (for continuation) and USDT-margined perpetual swaps (for fade). Exclude stablecoin bases (USDC, DAI, FDUSD, TUSD, USDE, PYUSD, USDP, EURT and any base with "USD" in its symbol) and leveraged tokens |
| Delisted | Included for the time they traded, if the data exists (no survivorship bias) |
| Bars | 1-minute candles: open time, OHLC, base volume, quote volume |
| Funding | Realized funding settlements for the swaps |
| Warm-up | 2019-12-25 to 2020-01-01 (features only) |
| Development | [2020-01-01, 2023-06-01) UTC: the extreme era (DeFi summer, 2021 meme and NFT mania, LUNA and FTX collapses) |
| Holdout | [2023-06-01, 2026-12-01) UTC, about the same length; **not fetched** until the holdout is authorized |

The split is half and half by time (decided by Oguz 2026-12-15). Development is deliberately the extreme, pump-heavy era; the holdout asks whether an edge found there survives the calmer market that followed. If 1m data before some date in 2020 or 2021 cannot be obtained, P0 reports it and the development start moves to the earliest complete month (a section 1 feasibility amendment), keeping the holdout start fixed.

### Amendment A1 (P0 feasibility; approved by Oguz 2026-12-15)

Evidence: P0 (`docs/data-discovery.md`) plus reviewer probes of the OKX archive catalog. Daily all-instrument spot candle bundles (`allspot-candlesticks-YYYY-MM-DD.zip`) exist from the 2020-01-02 file onward. They hold every instrument that traded that day on a full 1-minute grid, delisted ones included: in the 2021-05-19 bundle, 379 of 473 USDT pairs are no longer listed today. All-swap candle and funding bundles start with the 2021-09-01 file. Swap funding has gaps (no daily funding bundle on 2021-11-15, for example). REST reaches further back for swaps, but only for instruments still listed today, which would bias the sample toward survivors. Archive file dates are UTC+8, so a file labelled D covers D-1 16:00 UTC to D 16:00 UTC.

1. **Source.** OKX daily all-instrument archives are the only source of evaluation data: spot candles, swap candles and swap funding. REST is used only for verification samples.
2. **Continuation cells (spot):** development runs from 2020-01-01 16:00 UTC (start of the first bundle) to 2023-05-31 16:00 UTC.
3. **Fade cells (swap):** development runs from 2021-08-31 16:00 UTC to 2023-05-31 16:00 UTC. Earlier swap data exists only for survivors, and earlier funding does not exist.
4. **Development end.** The last 8 development hours (2023-05-31 16:00 to 24:00 UTC) are unused, because the file that holds them also holds holdout hours. The holdout start (2023-06-01) does not change.
5. **Funding gaps.** A fade event whose holding period (entry, exit] contains a funding settlement time with no recorded rate is dropped. The count of dropped events is reported per cell. Instruments are not excluded wholesale.
6. **Roster.** The universe at each minute is built from the instruments present in the bundles, filtered as in the Instruments row above. IDs with an `#OLD#<timestamp>` suffix are earlier incarnations of a reused ticker; they are separate instruments with their own history. Instrument names are parsed as strings, never as missing values ("NAN-USDT" is a real symbol).
7. **G6 halves.** Each cell uses the halves of its own window: spot [2020-01-01, 2021-09-15) and [2021-09-15, 2023-05-31 16:00); swap [2021-08-31 16:00, 2022-07-17) and [2022-07-17, 2023-05-31 16:00).

### Amendment A2 (P1 data definitions; approved by Oguz 2026-12-16)

Evidence: P1 (`docs/stage-0-verification.md`) plus reviewer checks. The archives store prices as long binary-float strings (`27332.799999999999272404`); parsed as float64 they match REST on 200 of 200 reviewer-sampled minutes (BTC-USDT-SWAP 2023-05-24, GRT-USDT 2021-12-20). Archive quote volume is missing on every spot row from 2021-08-31 16:00 UTC onward, and every swap row holds only the contract count `vol` (no currency or quote volume). Contract size `ctVal` is published only for swaps listed today: 84 of the 166 USDT swap IDs in development, holding 55% of swap bars. On BTC, ETH, DOGE and SHIB, REST `volCcy / vol` in 2021-12 equals today's `ctVal`. Monthly per-instrument archives also lack currency volume (LUNA-USDT-SWAP 2022-05). Amendment A2 fixes definitions only; no return had been computed when it was approved.

1. **Prices** are archive OHLC parsed as float64. Comparisons with REST use float equality, not decimal-string equality.
2. **Typical price** of a bar: `p = (high + low + close) / 3`.
3. **Spot quote volume** of every spot bar, over the whole window: `q = base_volume * p`, where `base_volume` is the archive `vol`. Archive `vol_quote` and `vol_ccy` are not used, so the definition does not change at 2021-08-31.
4. **Swap quote volume:** `q = contracts * ctVal * p`, with `contracts` the archive `vol`.
5. **ctVal for listed swaps** comes from today's public instruments endpoint, frozen in a pinned file with its SHA-256, and cross-checked against REST `volCcy / vol` on sampled development days.
6. **ctVal for delisted and `#OLD#` swap IDs** (82 IDs, 45% of swap bars) is inferred from the same-base spot market, using at most three inference rules declared in code before they are run. A rule may be used only if it reproduces the published ctVal exactly for every listed swap that has a same-base spot pair in development. If no rule does, those IDs are excluded from fade cells and the exclusion is reported. Because the exclusion would remove almost half of the swap data, the reviewer brings that outcome to Oguz before P3. Inference uses volumes only, never returns.
7. All eligibility and signal rules in sections 2 and 3 use this `q`.

### Amendment A3 (P1b; approved by Oguz 2026-12-16; replaces A2 clauses 4 to 6)

Evidence: P1b (`docs/coding_task/agent_result_3.md`). The one predeclared ctVal inference rule reproduced the published ctVal for 60 of 84 listed swaps; every miss was off by a factor of 10. The reviewer reproduced the BTC miss: on 2021-09-01 BTC-USDT-SWAP traded about 6.9 times the spot coin volume, so a spot-based ratio cannot identify ctVal. No return had been computed when A3 was approved.

1. **No ctVal is used in evaluation.** Swap bars keep their archive contract count `contracts` (`vol`).
2. **Swap volume surge** (section 3) uses contracts in place of quote volume: `c_L(t)` = contracts summed over (t-L, t], `B_L(t)` = the median of `c_L` over the same windows as section 3, and the condition is `c_L(t) >= 5 * B_L(t)`. A constant contract size cancels in this ratio.
3. **Swap liquidity** (section 2): the 24-hour and `q_L / L` rules are applied to the **same-base spot pair's** A2 quote volume over the same windows. The spot pair of a swap ID at minute t is the spot ID whose base symbol equals the swap's base symbol (the part before `-USDT`, ignoring any `#OLD#` suffix) and which has a bar at t. If no such spot ID, or more than one, exists at t, the swap is not eligible at t. The 7-day history and no-broken-gap rules apply to both the swap and its spot pair.
4. Spot volume usually understates swap liquidity (BTC: about 7 times less), so this filter is stricter than one on swap volume.
5. Swap IDs with no same-base spot pair at any development minute (22 IDs, 7.4% of swap bars in P1b) never become eligible; the count of such IDs and bars is reported.
6. The pinned instruments file stays as reference evidence only.

The warm-up period from 2019-12-25 is dropped. The 7-day history rule in section 2 already delays the first possible signal to about 2020-01-09.

Missing minutes: a gap of up to 5 minutes is filled as no-trade bars (OHLC = previous close, volume 0). A gap longer than 5 minutes breaks the series: no signal may use a window that crosses it, and an open trade exits at the close of the first bar after the gap.

## 2. Point-in-time eligibility

The position size is a parameter, **N** (USDT notional per trade). The liquidity rule scales with it, so the market is at least 10 times larger than our order (decided by Oguz 2026-12-15).

An instrument is eligible at minute t (the close of bar t) if:
- it has at least 10,080 bars (7 days) of history before t;
- its quote volume over the trailing 24 hours, (t - 24h, t], is at least 10 * N * 1440 / 60, i.e. 240 * N (on average, each hour trades at least 10 times our order);
- the average quote volume per minute over the signal window, `q_L(t) / L`, is at least 10 * N (our order is at most a tenth of a typical surge minute);
- the last 60 minutes contain no broken gap.

**The gated run uses N = 1,000 USDT** (confirmed by Oguz 2026-12-15). N = 10,000 and N = 100,000 are reported as informational sensitivity only, never used for selection or gates. The code takes N as a parameter.

## 3. Signal (fixed grid)

At the close of minute t, for lookback L:
- `r_L(t) = close_t / close_{t-L} - 1`
- `q_L(t)` = quote volume summed over bars (t-L, t]
- `B_L(t)` = median of `q_L` over the non-overlapping L-minute windows that end at t-L, t-2L, ... back to t - 7d (all strictly before the current window). If `B_L(t) = 0`, no signal.

**Pump signal:** `r_L(t) >= theta` and `q_L(t) >= 5 * B_L(t)`, on an eligible instrument.

**Cooldown:** after a signal in a cell, the same instrument cannot signal again in that cell for 120 minutes.

Grid: `L in {5, 15}` minutes, `theta in {0.05, 0.10}`, holding `H in {15, 60}` minutes, direction in {continuation on spot, fade on swap}. **16 cells.**

## 4. Trade model (per event, unit notional)

- Signal at the close of bar t. **Entry at the close of bar t+1** (one full minute of reaction). **Exit at the close of bar t+1+H**, or earlier only as the gap rule in section 1 requires.
- Slippage per side: `s = max(0.0010, 0.25 * (high - low) / close)` of the fill bar. It is adverse:
  - long: `Pe' = Pe * (1 + s_e)`, `Px' = Px * (1 - s_x)`, `gross = Px'/Pe' - 1`;
  - short: `Pe' = Pe * (1 - s_e)`, `Px' = Px * (1 + s_x)`, `gross = 1 - Px'/Pe'`.
- Taker fee per side: 0.0010 spot, 0.0005 swap. `net = gross - 2 * fee + funding`.
- Funding (swap only): sum of realized rates for settlements in (entry time, exit time]; a short receives `+rate`.
- An event whose exit would fall at or after the development end is dropped.
- Events on different instruments may overlap in time; each is weighted equally. Report the maximum number of concurrent open events.
- Informational sensitivity only, never used for selection or gates: slippage factor 0.10 and 0.50 instead of 0.25.

## 5. Metrics (per cell)

n events; mean, median and total net; hit rate; maximum concurrency; share of total net from the single best base asset; **day-block bootstrap** 95% lower bound of the mean (resample whole UTC days of events with replacement, 10,000 resamples, seed `20261215`, percentile method).

## 6. Random-entry baseline

For seed `s` in `202612150000 .. 202612150999` and each event e of the cell (instrument i, signal time t): draw a minute t' uniformly from [t - 7d, t + 7d] on instrument i among minutes that are eligible (section 2), at least 120 minutes away from every signal of that cell on i, and whose entry and exit bars lie inside the development window. Apply the same direction, H and costs. A seed's score is the mean net over its draws. If an event has no valid t', it is dropped from that seed and the count is reported.

The cell **beats** a seed if its mean net is strictly greater than the seed's mean.

## 7. Selection and development gates

**Selection:** among cells with n >= 200, pick the highest bootstrap lower bound. Ties go to the higher mean, then the lower theta, then the shorter L, then the shorter H, then continuation before fade.

The selected cell passes Stage 1 only if **all** hold:
- G1: n >= 200;
- G2: mean net > 0;
- G3: bootstrap 95% lower bound > 0;
- G4: beats at least 951 of 1,000 random seeds;
- G5: total net > 0 and no single base asset contributes more than 25% of it;
- G6: mean net > 0 in each half of development ([2020-01-01, 2021-09-15) and [2021-09-15, 2023-06-01)).

**Budget:** one development round. If no cell has n >= 200 or the selected cell fails any gate, the verdict is `Stage 1 FAIL`, final. If it passes, Oguz decides whether to fetch and score the holdout.

## 8. Holdout gate (only if Stage 1 passes and Oguz authorizes)

The selected cell, unchanged, scored once on the holdout: n >= 100, mean net > 0, bootstrap lower bound > 0, beats at least 951 of 1,000 seeds (`202612151000 .. 202612151999`), G5 as above. Then Stage 2 (live websocket recording and paper trading, see IDEA.md) needs its own spec.

## 9. Engineering requirements

- Python 3.11 package `okx_pump` under `src/`, a CLI per module, pytest with hand-computed synthetic fixtures for every formula above (signal, baseline median, cooldown, gaps, slippage, fees, funding, bootstrap, random placement, selection, gates).
- Snapshots pinned by SHA-256 manifest; evaluation output replays byte for byte offline.
- The development evaluator must refuse any bar with open time >= 2023-06-01, independently of the snapshot contents.

## 9a. Reviewer clarifications (2026-12-16, before any signal or return was computed)

These settle mechanics the sections above leave open. None changes an approved number.

- C1 **Bars.** "Bar" means a real or gap-filled bar of the instrument (fill rule in section 1). Filled swap bars have `contracts = 0`. History counts (section 2) count such bars.
- C2 **Baseline windows.** `B_L(t)` uses the windows ending at `t - kL` for `k = 1 .. 10080 / L`. A window that crosses a broken gap is skipped. If no window remains, no signal.
- C3 **Broken gaps.** No signal at t if (t - L, t] or the last 60 minutes cross a broken gap. For a swap at t, the same check applies to its spot pair.
- C4 **Cooldown.** It starts at an emitted signal. A suppressed signal does not restart it.
- C5 **Funding.** Times are bar close times (open time + 60 s). Nominal slots are 00:00, 08:00 and 16:00 UTC. A record with `funding_time` in [slot, slot + 60 s] belongs to that slot and is dated at the slot; any other record is off-grid and dated at its own time. Credit the sum of rates whose date is in (entry close time, exit close time] (a short receives `+rate`). A nominal slot in that interval with no record of its own drops the event (A1 clause 5). (Sharpened 2026-12-16 after P2 review; same intent.)
- C6 **Windows per cell.** Spot cells use the A1 spot window, swap cells the A1 swap window. Events and random draws need signal, entry and exit inside the cell's window. G6 uses A1 clause 7 halves, assigned by signal time.
- C7 **Bootstrap.** Group a cell's events by the UTC day of the signal time; D = number of distinct days. With `rng = numpy.random.default_rng(20261215)`, draw `rng.integers(0, D, size=D)` once per resample, in resample order. The statistic is the mean of all events in the drawn days. Take the 2.5th percentile with `numpy.percentile(..., method="linear")`.
- C8 **Random baseline.** For each seed, `rng = numpy.random.default_rng(seed)`. Order events by (signal time, inst_id). For each, draw one index uniformly from its valid minutes in ascending order. Valid minutes satisfy section 6, C3, C5 and C6. The pump condition is not required.
- C9 **Concentration (G5).** A base's share is the sum of its events' net divided by the cell's total net. G5 requires total > 0 and every share <= 0.25.
- C10 **Concurrency.** Two events overlap if their (entry close, exit close] intervals intersect.

## 10. Work plan

| Task | What | Needs |
|---|---|---|
| P0 | Scaffold; data discovery report (archives, depth, delisted, rate limits, storage, fetch-time estimate). No candle data in the holdout window and no returns. | this draft |
| P1 | Stage 0: fetch, verify and pin the development snapshot | Oguz approval of SPEC (with any P0 amendment) |
| P2 | Signal, trade model, baseline, bootstrap, gates on synthetic fixtures only | P1 pass |
| P3 | The single development run plus an offline replay | P2 pass, reviewer authorization |
