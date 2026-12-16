# Agent result 4: P1c snapshot v2

Commits: `56b4272` (A3 build and verify), `b7b5a8e` (ordered replay prefetch); final verification and handoff commit follows.
Tests: 41 passed. Raw ZIPs were rehashed against the manifest before each build.
P1b declared one inference rule although A2 permitted up to three; the rule failed and A3 supersedes ctVal inference.
v2 manifest SHA-256: `b350b8929f450ed974efe49881f05a548d133fb1aeac81fc5b81cff3c9637300`. Offline replay: `b350b8929f450ed974efe49881f05a548d133fb1aeac81fc5b81cff3c9637300`; 69 files matched byte for byte.
Funding, roster and conflicts were copied from v1 and pinned by their hashes in the v2 manifest.

## Counts

Null spot quote volume: 0. Null swap contracts: 0.
Swap minutes with zero spot candidates: 1,781,631; several candidates: 0.
For 82 unlisted IDs: zero 1,780,637; several 0.
No spot pair at any minute: 3 IDs, 1,634,937 bars. P1b found 22 IDs and 8,415,017 bars using only plain spot IDs. V2 also matches `#OLD#` spot IDs by base and uses actual minute overlap; that accounts for the smaller count.

MNBTC-USDT-SWAP (544,979), TESTD-USDT-SWAP (544,979), TESTE-USDT-SWAP (544,979).

Development spot quote volume by UTC year:

- 2020: 4.96357e+11 USDT
- 2021: 2.13396e+12 USDT
- 2022: 8.00914e+11 USDT
- 2023: 1.8479e+11 USDT

## REST volume checks

Seed 20261216. One bounded 100-minute window per listed instrument-day. Errors are `|A2 quote / REST volCcyQuote - 1|` over shared nonzero minutes. There is no pass threshold.

| Product | Instrument | Day | OHLC float equal / shared | Volume result |
| --- | --- | --- | ---: | ---: |
| spot_candles | GAS-USDT | 2020-12-30 | 100/100 | n=43, median=1.1102230246251565e-16, p99=0.0036608075809633194 |
| spot_candles | GRT-USDT | 2021-12-20 | 100/100 | n=100, median=0.00028939880431988474, p99=0.0018959220729641893 |
| spot_candles | QTUM-USDT | 2021-02-12 | 100/100 | n=100, median=0.00036267764043090844, p99=0.0022254513605991524 |
| spot_candles | DOT-USDT | 2021-11-12 | 100/100 | n=100, median=0.00023496899808311822, p99=0.0012213008909238625 |
| spot_candles | RAY-USDT | 2022-06-03 | 100/100 | n=77, median=2.220446049250313e-16, p99=0.0019765839077855434 |
| spot_candles | NEAR-USDT | 2022-05-21 | 100/100 | n=99, median=0.00016326942496269758, p99=0.0007837905211348079 |
| spot_candles | XAUT-USDT | 2023-05-09 | 100/100 | n=4, median=1.9774804372763022e-05, p99=0.00024304015897263159 |
| spot_candles | DOGE-USDT | 2023-01-07 | 100/100 | n=99, median=5.8829309729779844e-05, p99=0.0004159986751660375 |
| spot_candles | LTC-USDT | 2020-12-30 | 100/100 | n=100, median=0.00022217507420912996, p99=0.0009882732573548696 |
| spot_candles | DOGE-USDT | 2020-12-30 | 100/100 | n=98, median=0.00020521748586399546, p99=0.0014198359577310626 |
| swap_candles | DOGE-USDT-SWAP | 2021-09-01 | 100/100 | contracts=100/100 |
| swap_candles | CHZ-USDT-SWAP | 2021-09-01 | 100/100 | contracts=100/100 |
| swap_candles | MAGIC-USDT-SWAP | 2023-02-02 | 100/100 | contracts=100/100 |
| swap_candles | LDO-USDT-SWAP | 2023-02-02 | 100/100 | contracts=100/100 |
| swap_candles | FIL-USDT-SWAP | 2021-09-01 | 100/100 | contracts=100/100 |

Not verified: holdout prices, returns, signals, historical point-in-time spot instrument listings, or REST values beyond the sampled windows. The pairing table uses bar presence and may split a continuous interval at a month boundary.
