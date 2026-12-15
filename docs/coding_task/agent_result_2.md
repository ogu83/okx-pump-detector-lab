# P1 Stage 0 handoff

- Approval `936df16`. Oguz's subsequent amendment `cffc578` sets the gated position size to 1,000 USDT. This snapshot stage uses no position size.
- Pipeline implementation `6dc29a8`. Acquisition/build overlap `5f275ff`. Snapshot publication lock `26d5bdd`. Verification checkpoint `8418861`. Exact live-ID sampling `f5fa44c`. Funding assessment window `f9c520a`.
- Exact test summary `32 passed in 1.78s`

Created the `okx_pump.market_data` fetch/build/verify CLI, its archive, build and verification modules, the synthetic test files, and the [full verification report](../stage-0-verification.md). Adapted the predecessor's SHA-256 manifest and staged snapshot publication approach from `market_data/snapshot.py`.

## Acquisition and pinned output

| Product | ZIPs | Downloaded bytes | Missing catalog labels (UTC+8) | Missing at CDN |
| --- | ---: | ---: | --- | --- |
| spot_candles | 1,246 | 18,061,662,925 | none (0) | none |
| swap_candles | 638 | 2,192,407,334 | none (0) | none |
| swap_funding | 530 | 3,260,345 | 2021-10-01 through 2022-01-16 (108) | none |

Acquisition took about 62.6 minutes of wall time including catalog checks and resume. Total 20,257,330,604 bytes. Verification rehashed 2,414 raw ZIPs. All data requests were for file periods ending at or before 2023-05-31 16:00 UTC. REST probes used the same exclusive record cutoff. No records at or beyond that cutoff were fetched.

Manifest SHA-256 `f7dad6b5c1cdf6d68748f38c977e6408a6b53acde634a182047f59ccca1032ab`. Offline replay SHA-256 `f7dad6b5c1cdf6d68748f38c977e6408a6b53acde634a182047f59ccca1032ab`. All 68 output files matched byte-for-byte. Total snapshot size 9,798,289,807 bytes.

| Product | Output rows | Output bytes | Exact extra duplicates | Conflict keys | Distinct conflict rows | Short / total instrument-days |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| spot_candles | 851,919,184 | 8,453,993,052 | 158,963,473 | 336 | 672 | 1,586 / 591,957 |
| swap_candles | 113,426,870 | 1,341,449,285 | 16,565,515 | 0 | 0 | 472 / 78,821 |
| swap_funding | 193,862 | 2,734,147 | 0 | 0 | 0 | n/a |

## Instruments and REST

| UTC year | Spot IDs / absent live | Swap IDs / absent live |
| --- | ---: | ---: |
| 2020 | 479 / 406 | - |
| 2021 | 685 / 571 | 124 / 61 |
| 2022 | 652 / 523 | 148 / 77 |
| 2023 | 464 / 323 | 133 / 49 |

REST seed 20261215. Exact comparisons used source decimals. The Parquet float64 projection was also verified for sampled instrument-days.

- spot_candles. 10 days, 2,880/11,520 exact on OHLC and both volumes, 3,269/11,520 on OHLC alone, 2,880 archive-only minutes, 0 REST-only minutes, 0 REST errors. Missing base / quote volumes 0 / 463,480,909.
- swap_candles. 10 days, 0/14,400 exact on OHLC and both volumes, 72/14,400 on OHLC alone, 0 archive-only minutes, 0 REST-only minutes, 0 REST errors. Missing base / quote volumes 113,426,870 / 113,426,870.

The builder uses spot base `vol`, swap base `vol_ccy`, and quote `vol_quote`. For older spot rows with no `vol_quote`, it uses `vol_ccy`. The early LTC and XRP probe matched this field on 515 nonzero minutes against REST. Spot quote volume is missing on every row from August 31, 2021 at 16:00 UTC onward. Every swap bar lacks both currency volumes. The report gives the exact comparisons and coverage counts.

## Funding present / expected

Nominal 00:00, 08:00 and 16:00 UTC cadence during each observed candle life, with a 60-second assessment window. The verification report lists unfilled slots and longer delays.

| UTC month | BTC swap | ETH swap | DOGE swap | ETC swap |
| --- | ---: | ---: | ---: | ---: |
| 2021-08 | 1/1 | 1/1 | 1/1 | 1/1 |
| 2021-09 | 89/90 | 89/90 | 89/90 | 89/90 |
| 2021-10 | 0/93 | 0/93 | 0/93 | 0/93 |
| 2021-11 | 0/90 | 0/90 | 0/90 | 0/90 |
| 2021-12 | 0/93 | 0/93 | 0/93 | 0/93 |
| 2022-01 | 46/93 | 46/93 | 46/93 | 46/93 |
| 2022-02 | 83/84 | 83/84 | 74/84 | 83/84 |
| 2022-03 | 93/93 | 93/93 | 93/93 | 93/93 |
| 2022-04 | 90/90 | 90/90 | 90/90 | 90/90 |
| 2022-05 | 93/93 | 93/93 | 93/93 | 93/93 |
| 2022-06 | 90/90 | 90/90 | 90/90 | 90/90 |
| 2022-07 | 93/93 | 93/93 | 93/93 | 93/93 |
| 2022-08 | 93/93 | 93/93 | 93/93 | 93/93 |
| 2022-09 | 90/90 | 90/90 | 90/90 | 90/90 |
| 2022-10 | 93/93 | 93/93 | 93/93 | 93/93 |
| 2022-11 | 90/90 | 90/90 | 90/90 | 90/90 |
| 2022-12 | 93/93 | 93/93 | 93/93 | 93/93 |
| 2023-01 | 93/93 | 93/93 | 93/93 | 93/93 |
| 2023-02 | 84/84 | 84/84 | 84/84 | 84/84 |
| 2023-03 | 93/93 | 93/93 | 93/93 | 93/93 |
| 2023-04 | 90/90 | 90/90 | 90/90 | 90/90 |
| 2023-05 | 92/92 | 92/92 | 92/92 | 92/92 |

## Not verified

- Historical per-contract changes to the published funding schedule. The report states the nominal cadence used and lists off-grid records.
- Archive-to-REST agreement outside the selected instrument-days. The measured discrepancies and missing currency volumes are preserved and reported.
- An empirical swap currency-volume column match. Both currency-volume fields were null in the swap archives.
