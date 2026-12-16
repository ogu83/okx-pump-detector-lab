# Stage 0 verification

Snapshot manifest SHA-256 `f7dad6b5c1cdf6d68748f38c977e6408a6b53acde634a182047f59ccca1032ab`.
Replay manifest SHA-256 `f7dad6b5c1cdf6d68748f38c977e6408a6b53acde634a182047f59ccca1032ab`.
Verified 2,414 raw ZIP hashes and 68 replay output hashes.
The snapshot occupies 9,798,289,807 bytes.

## Bounds and candle quality

| Product | Rows | Earliest UTC | Latest UTC | Exact extra duplicates | Conflicting minutes | Distinct conflicting rows | Short days / instrument-days |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: |
| spot_candles | 851,919,184 | 2020-01-01 16:00:00 | 2023-05-31 15:59:00 | 158,963,473 | 336 | 672 | 1,586 / 591,957 |
| swap_candles | 113,426,870 | 2021-08-31 16:00:00 | 2023-05-31 15:59:00 | 16,565,515 | 0 | 0 | 472 / 78,821 |
| swap_funding | 193,862 | 2021-08-31 16:00:00 | 2023-05-31 08:00:11 | 0 | 0 | 0 | n/a |

Worst spot_candles days by rows remaining: MASK-USDT 2021-02-24 (18), DYDX-USDT 2021-09-08 (33), BZZ-USDT 2021-06-21 (45), SD-USDT 2022-03-15 (60), GFT-USDT#OLD#1733216963459 2023-02-08 (90).
Missing base volume on 0 rows and missing quote volume on 463,480,909 rows. Legacy spot quote fallback used on 388,438,275 rows.

Worst swap_candles days by rows remaining: ARB-USDT-SWAP 2023-03-23 (119), LUNA-USDT-SWAP 2022-05-28 (124), CORE-USDT-SWAP 2023-02-08 (125), APE-USDT-SWAP 2022-03-17 (179), KDA-USDT-SWAP 2022-06-01 (209).
Missing base volume on 113,426,870 rows and missing quote volume on 113,426,870 rows. Legacy spot quote fallback used on 0 rows.

Spot quote volume is populated through 2021-08-31 15:59 UTC. Every spot row from 2021-08-31 16:00 UTC onward has null quote volume. The monthly null counts are recorded in the verification evidence.

## Point-in-time universe

| Product | UTC year | Eligible IDs | Absent from current live inventory |
| --- | ---: | ---: | ---: |
| spot_candles | 2020 | 479 | 406 |
| spot_candles | 2021 | 685 | 571 |
| spot_candles | 2022 | 652 | 523 |
| spot_candles | 2023 | 464 | 323 |
| swap_candles | 2021 | 124 | 61 |
| swap_candles | 2022 | 148 | 77 |
| swap_candles | 2023 | 133 | 49 |

## REST sample

Seed 20261215. Dates were shuffled by calendar file year before sampling one instrument with an exact archived ID in the current live inventory per selected date. The open time and amount comparison uses exact decimals from the original source fields. Parquet projections were checked as float64.

| Product | UTC+8 file label | Instrument | Archive rows | REST rows | Shared minutes | Exact OHLC and both volumes |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| spot_candles | 2020-12-30 | GAS-USDT | 1440 | 1440 | 1440 | 1440 |
| spot_candles | 2020-11-02 | ZEN-USDT | 1440 | 0 | 0 | 0 |
| spot_candles | 2020-03-22 | SPK-USDT | 1440 | 0 | 0 | 0 |
| spot_candles | 2021-12-20 | GRT-USDT | 1440 | 1440 | 1440 | 0 |
| spot_candles | 2021-02-12 | QTUM-USDT | 1440 | 1440 | 1440 | 1440 |
| spot_candles | 2021-11-12 | DOT-USDT | 1440 | 1440 | 1440 | 0 |
| spot_candles | 2022-06-03 | RAY-USDT | 1440 | 1440 | 1440 | 0 |
| spot_candles | 2022-05-21 | NEAR-USDT | 1440 | 1440 | 1440 | 0 |
| spot_candles | 2023-05-09 | XAUT-USDT | 1440 | 1440 | 1440 | 0 |
| spot_candles | 2023-01-07 | DOGE-USDT | 1440 | 1440 | 1440 | 0 |
| swap_candles | 2021-09-27 | SUSHI-USDT-SWAP | 1440 | 1440 | 1440 | 0 |
| swap_candles | 2021-11-13 | BAT-USDT-SWAP | 1440 | 1440 | 1440 | 0 |
| swap_candles | 2021-09-25 | RSR-USDT-SWAP | 1440 | 1440 | 1440 | 0 |
| swap_candles | 2022-05-06 | XLM-USDT-SWAP | 1440 | 1440 | 1440 | 0 |
| swap_candles | 2022-07-18 | ETC-USDT-SWAP | 1440 | 1440 | 1440 | 0 |
| swap_candles | 2022-05-03 | UMA-USDT-SWAP | 1440 | 1440 | 1440 | 0 |
| swap_candles | 2022-06-18 | APE-USDT-SWAP | 1440 | 1440 | 1440 | 0 |
| swap_candles | 2023-05-24 | BTC-USDT-SWAP | 1440 | 1440 | 1440 | 0 |
| swap_candles | 2023-05-20 | QTUM-USDT-SWAP | 1440 | 1440 | 1440 | 0 |
| swap_candles | 2023-03-03 | IOTA-USDT-SWAP | 1440 | 1440 | 1440 | 0 |

On 8,910 shared nonzero REST-volume spot_candles minutes, exact candidate matches against REST base volume were {'vol': 2272, 'vol_ccy': 0, 'vol_quote': 0}. Exact matches against REST quote volume were {'vol': 0, 'vol_ccy': 2225, 'vol_quote': 0}.

On 14,148 shared nonzero REST-volume swap_candles minutes, exact candidate matches against REST base volume were {'vol': 2689, 'vol_ccy': 0, 'vol_quote': 0}. Exact matches against REST quote volume were {'vol': 0, 'vol_ccy': 0, 'vol_quote': 0}.

The snapshot uses `vol_quote` for quote volume and falls back to `vol_ccy` when legacy spot exports omit it. It uses `vol` for spot base volume and `vol_ccy` for swap base volume. [OKX candle field definitions](https://www.okx.com/docs-v5/en/#order-book-trading-market-data-get-candlesticks-history)

## Funding

Cells give present / nominal scheduled settlements. Expected slots use the 00:00, 08:00 and 16:00 UTC cadence during the observed candle life inside development. Each slot accepts one assessment within 60 seconds after its scheduled time. The original archive timestamps are retained. Historical per-instrument schedule changes were not independently reconstructed. [OKX funding schedule](https://www.okx.com/help/perps-funding-fee-mechanism)

| UTC month | BTC-USDT-SWAP | ETH-USDT-SWAP | DOGE-USDT-SWAP | ETC-USDT-SWAP |
| --- | ---: | ---: | ---: | ---: |
| 2021-08 | 1 / 1 | 1 / 1 | 1 / 1 | 1 / 1 |
| 2021-09 | 89 / 90 | 89 / 90 | 89 / 90 | 89 / 90 |
| 2021-10 | 0 / 93 | 0 / 93 | 0 / 93 | 0 / 93 |
| 2021-11 | 0 / 90 | 0 / 90 | 0 / 90 | 0 / 90 |
| 2021-12 | 0 / 93 | 0 / 93 | 0 / 93 | 0 / 93 |
| 2022-01 | 46 / 93 | 46 / 93 | 46 / 93 | 46 / 93 |
| 2022-02 | 83 / 84 | 83 / 84 | 74 / 84 | 83 / 84 |
| 2022-03 | 93 / 93 | 93 / 93 | 93 / 93 | 93 / 93 |
| 2022-04 | 90 / 90 | 90 / 90 | 90 / 90 | 90 / 90 |
| 2022-05 | 93 / 93 | 93 / 93 | 93 / 93 | 93 / 93 |
| 2022-06 | 90 / 90 | 90 / 90 | 90 / 90 | 90 / 90 |
| 2022-07 | 93 / 93 | 93 / 93 | 93 / 93 | 93 / 93 |
| 2022-08 | 93 / 93 | 93 / 93 | 93 / 93 | 93 / 93 |
| 2022-09 | 90 / 90 | 90 / 90 | 90 / 90 | 90 / 90 |
| 2022-10 | 93 / 93 | 93 / 93 | 93 / 93 | 93 / 93 |
| 2022-11 | 90 / 90 | 90 / 90 | 90 / 90 | 90 / 90 |
| 2022-12 | 93 / 93 | 93 / 93 | 93 / 93 | 93 / 93 |
| 2023-01 | 93 / 93 | 93 / 93 | 93 / 93 | 93 / 93 |
| 2023-02 | 84 / 84 | 84 / 84 | 84 / 84 | 84 / 84 |
| 2023-03 | 93 / 93 | 93 / 93 | 93 / 93 | 93 / 93 |
| 2023-04 | 90 / 90 | 90 / 90 | 90 / 90 | 90 / 90 |
| 2023-05 | 92 / 92 | 92 / 92 | 92 / 92 | 92 / 92 |

### BTC-USDT-SWAP

- Missing nominal UTC slots 2021-09-30 16:00:00 to 2022-01-16 08:00:00 (324).
- Missing nominal UTC slots 2022-02-25 08:00:00 to 2022-02-25 08:00:00 (1).
- Missing nominal UTC slots 2022-12-18 16:00:00 to 2022-12-18 16:00:00 (1).
- Settlement outside the matched assessment windows at 2022-12-18 18:54:00 UTC.

### ETH-USDT-SWAP

- Missing nominal UTC slots 2021-09-30 16:00:00 to 2022-01-16 08:00:00 (324).
- Missing nominal UTC slots 2022-02-25 08:00:00 to 2022-02-25 08:00:00 (1).
- Missing nominal UTC slots 2022-12-18 08:00:00 to 2022-12-18 16:00:00 (2).
- Settlement outside the matched assessment windows at 2022-12-18 08:01:01 UTC.
- Settlement outside the matched assessment windows at 2022-12-18 18:54:00 UTC.

### DOGE-USDT-SWAP

- Missing nominal UTC slots 2021-09-30 16:00:00 to 2022-01-16 08:00:00 (324).
- Missing nominal UTC slots 2022-02-22 08:00:00 to 2022-02-25 08:00:00 (10).
- Missing nominal UTC slots 2022-12-18 08:00:00 to 2022-12-18 16:00:00 (2).
- Settlement outside the matched assessment windows at 2022-12-18 08:48:45 UTC.
- Settlement outside the matched assessment windows at 2022-12-18 18:54:06 UTC.

### ETC-USDT-SWAP

- Missing nominal UTC slots 2021-09-30 16:00:00 to 2022-01-16 08:00:00 (324).
- Missing nominal UTC slots 2022-02-25 08:00:00 to 2022-02-25 08:00:00 (1).
- Missing nominal UTC slots 2022-12-18 08:00:00 to 2022-12-18 16:00:00 (2).
- Settlement outside the matched assessment windows at 2022-12-18 08:04:34 UTC.
- Settlement outside the matched assessment windows at 2022-12-18 18:54:01 UTC.

## Missing input files

- spot_candles catalog missing labels: none. CDN missing labels: none.
- swap_candles catalog missing labels: none. CDN missing labels: none.
- swap_funding catalog missing labels: 2021-10-01, 2021-10-02, 2021-10-03, 2021-10-04, 2021-10-05, 2021-10-06, 2021-10-07, 2021-10-08, 2021-10-09, 2021-10-10, 2021-10-11, 2021-10-12, 2021-10-13, 2021-10-14, 2021-10-15, 2021-10-16, 2021-10-17, 2021-10-18, 2021-10-19, 2021-10-20, 2021-10-21, 2021-10-22, 2021-10-23, 2021-10-24, 2021-10-25, 2021-10-26, 2021-10-27, 2021-10-28, 2021-10-29, 2021-10-30, 2021-10-31, 2021-11-01, 2021-11-02, 2021-11-03, 2021-11-04, 2021-11-05, 2021-11-06, 2021-11-07, 2021-11-08, 2021-11-09, 2021-11-10, 2021-11-11, 2021-11-12, 2021-11-13, 2021-11-14, 2021-11-15, 2021-11-16, 2021-11-17, 2021-11-18, 2021-11-19, 2021-11-20, 2021-11-21, 2021-11-22, 2021-11-23, 2021-11-24, 2021-11-25, 2021-11-26, 2021-11-27, 2021-11-28, 2021-11-29, 2021-11-30, 2021-12-01, 2021-12-02, 2021-12-03, 2021-12-04, 2021-12-05, 2021-12-06, 2021-12-07, 2021-12-08, 2021-12-09, 2021-12-10, 2021-12-11, 2021-12-12, 2021-12-13, 2021-12-14, 2021-12-15, 2021-12-16, 2021-12-17, 2021-12-18, 2021-12-19, 2021-12-20, 2021-12-21, 2021-12-22, 2021-12-23, 2021-12-24, 2021-12-25, 2021-12-26, 2021-12-27, 2021-12-28, 2021-12-29, 2021-12-30, 2021-12-31, 2022-01-01, 2022-01-02, 2022-01-03, 2022-01-04, 2022-01-05, 2022-01-06, 2022-01-07, 2022-01-08, 2022-01-09, 2022-01-10, 2022-01-11, 2022-01-12, 2022-01-13, 2022-01-14, 2022-01-15, 2022-01-16. CDN missing labels: none.

Full request evidence, including per-sample mismatch counts, is under ignored `data/verification/stage-0/`. Replay used the pinned raw ZIPs without network calls.
# A2 volume-layer gate (2026-12-16)

All 2,414 raw ZIP hashes were rechecked against the pinned raw manifest. The public SWAP instruments response is pinned at `data/reference/swap-instruments-2026-12-16.json` with SHA-256 `d59add5eb3ffbbb63eb3ea77d88895e169409e29eb334720816aac0e42fce741`. Ten listed swap development days matched published `ctVal` on 995 of 995 nonzero REST minutes. The predeclared spot/swap volume-ratio rule matched 60 of 84 listed swaps with spot overlap and missed 24. A2 requires zero misses, so the v2 build stopped. The 82 unlisted swap IDs hold 50,640,990 of 113,426,870 swap bars (44.65%). See [agent_result_3.md](coding_task/agent_result_3.md) for the misses and exclusions.

# A3 snapshot v2 verification (2026-12-16)

The A2/A3 snapshot and independent offline replay matched byte for byte across 69 files; both manifests have SHA-256 `b350b8929f450ed974efe49881f05a548d133fb1aeac81fc5b81cff3c9637300`. The build rehashed all 2,414 pinned raw ZIPs first. Spot quote volume uses archive `vol` times typical price; swap bars keep archive `vol` as `contracts`. There were zero null spot quote volumes and zero null swap contracts. Minute-presence pairing found 1,781,631 swap minutes with no spot candidate and none with several candidates. Three swap IDs, holding 1,634,937 bars, never had a spot pair; P1b's 22-ID estimate used plain spot IDs only, while A3 also pairs `#OLD#` spot IDs by base. Ten spot REST samples had 1,000/1,000 float-equal OHLC tuples; five swap samples had 500/500 matching contract counts. Per-sample quote-volume errors and annual totals are in [agent_result_4.md](coding_task/agent_result_4.md).

