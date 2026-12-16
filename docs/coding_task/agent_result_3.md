# Agent result 3: A2 inference gate STOP

Commits: `604e9bf` froze rule and tests before evaluation; final documentation/code commit follows this handoff.
Tests: 35 passed. All 2,414 raw ZIP hashes matched the raw manifest before the one instruments request.
Pinned public SWAP instruments: `data\reference\swap-instruments-2026-12-16.json`, SHA-256 `d59add5eb3ffbbb63eb3ea77d88895e169409e29eb334720816aac0e42fce741`.
The response contains the published `ctVal`, `ctValCcy`, `ctType`, and `settleCcy` fields; evaluation used USDT-settled linear swaps with a nonempty `ctValCcy`.

## Contract-size REST cross-check

Seed 20261216; one development archive day per instrument. For each nonzero REST minute, compared `volCcy / vol` with pinned ctVal using relative float tolerance 1e-10.

| Instrument | Day | ctVal | Matches / nonzero minutes |
| --- | --- | ---: | ---: |
| CHZ-USDT-SWAP | 2021-09-01 | 10 | 100 / 100 |
| QTUM-USDT-SWAP | 2021-09-01 | 1 | 100 / 100 |
| DOGE-USDT-SWAP | 2021-09-01 | 1000 | 100 / 100 |
| BTC-USDT-SWAP | 2021-09-01 | 0.01 | 100 / 100 |
| CRO-USDT-SWAP | 2021-09-01 | 10 | 100 / 100 |
| FIL-USDT-SWAP | 2021-09-01 | 0.1 | 100 / 100 |
| WOO-USDT-SWAP | 2023-02-14 | 10 | 96 / 96 |
| PEPE-USDT-SWAP | 2023-05-03 | 1e+07 | 100 / 100 |
| LDO-USDT-SWAP | 2023-02-02 | 1 | 99 / 99 |
| MAGIC-USDT-SWAP | 2023-02-02 | 1 | 100 / 100 |

## Predeclared inference rule

`turnover_ratio`: median of same-minute positive spot base volume / swap contracts on the first observed overlapping development day, snapped to the nearest published ctVal (smaller value breaks ties).

| Rule | Evaluated listed swaps | Exact hits | Misses |
| --- | ---: | ---: | ---: |
| turnover_ratio | 84 | 60 | 24 |

Every miss (published -> inferred):

- ADA-USDT-SWAP: 100 -> 10
- API3-USDT-SWAP: 1 -> 10
- APT-USDT-SWAP: 1 -> 0.1
- AR-USDT-SWAP: 0.1 -> 1
- BLUR-USDT-SWAP: 10 -> 1
- BTC-USDT-SWAP: 0.01 -> 0.001
- CELO-USDT-SWAP: 1 -> 10
- CORE-USDT-SWAP: 1 -> 0.1
- CRO-USDT-SWAP: 10 -> 100
- DOGE-USDT-SWAP: 1000 -> 100
- ETH-USDT-SWAP: 0.1 -> 0.01
- GALA-USDT-SWAP: 10 -> 1
- GMT-USDT-SWAP: 1 -> 0.1
- LTC-USDT-SWAP: 1 -> 0.1
- LUNA-USDT-SWAP: 1 -> 0.1
- MASK-USDT-SWAP: 1 -> 0.1
- OP-USDT-SWAP: 1 -> 0.1
- ORDI-USDT-SWAP: 0.1 -> 0.01
- PEPE-USDT-SWAP: 1e+07 -> 1e+06
- SHIB-USDT-SWAP: 1e+06 -> 100000
- SNX-USDT-SWAP: 1 -> 10
- TRX-USDT-SWAP: 1000 -> 100
- UMA-USDT-SWAP: 0.1 -> 1
- ZRX-USDT-SWAP: 10 -> 100

No rule qualifies under A2's zero-miss criterion. No ctVal was assigned to an unlisted ID. The task stops after step 3; no v2 snapshot, replay, manifest, REST quote-volume error, or yearly totals exist.

## Exclusions at this gate

Unlisted swap IDs account for 50,640,990 / 113,426,870 bars (44.65%). They are all excluded from any prospective v2 until Oguz decides how to handle the failed inference gate.

No same-base spot pair: 22 IDs, 8,415,017 bars:

AIDOGE-USDT-SWAP#OLD#1754035893693, ANC-USDT-SWAP, BTT-USDT-SWAP#OLD#1668067907388, DOME-USDT-SWAP#OLD#1678262716381, FITFI-USDT-SWAP#OLD#1724313759359, GFT-USDT-SWAP#OLD#1733213753940, GLMR-USDT-SWAP#OLD#1681887901028, KDA-USDT-SWAP, LUNC-USDT-SWAP#OLD#1758183079832, MIR-USDT-SWAP, MNBTC-USDT-SWAP, NYM-USDT-SWAP#OLD#1668672309841, SOS-USDT-SWAP#OLD#1668499305769, STARL-USDT-SWAP#OLD#1716451263471, SWRV-USDT-SWAP, TESTD-USDT-SWAP, TESTE-USDT-SWAP, TORN-USDT-SWAP#OLD#1664179251694, UMEE-USDT-SWAP#OLD#1669359691880, USTC-USDT-SWAP#OLD#1758183140184, WEMIX-USDT-SWAP#OLD#1670490218589, WNXM-USDT-SWAP#OLD#1668412997084.

All other unlisted IDs (including those with no positive sampled overlap):

ALPHA-USDT-SWAP#OLD#1751616663583, ANT-USDT-SWAP#OLD#1716451253696, ASTR-USDT-SWAP#OLD#1668585891947, BABYDOGE-USDT-SWAP#OLD#1669370571881, BADGER-USDT-SWAP#OLD#1753431814198, BAL-USDT-SWAP#OLD#1753431748057, BNT-USDT-SWAP, BSV-USDT-SWAP#OLD#1749715695503, BTM-USDT-SWAP, BTTOLD-USDT-SWAP, BZZ-USDT-SWAP, CEL-USDT-SWAP#OLD#1721030511294, CETUS-USDT-SWAP, CONV-USDT-SWAP, CQT-USDT-SWAP#OLD#1661587270062, CSPR-USDT-SWAP#OLD#1754036071721, CVC-USDT-SWAP, DASH-USDT-SWAP#OLD#1702973302462, DORA-USDT-SWAP#OLD#1692864095838, EFI-USDT-SWAP, ELON-USDT-SWAP#OLD#1669363282266, ENJ-USDT-SWAP#OLD#1692864117899, EOS-USDT-SWAP#OLD#1747929879402, FLM-USDT-SWAP#OLD#1761293947899, FTM-USDT-SWAP#OLD#1736237836304, GODS-USDT-SWAP#OLD#1758873889462, JST-USDT-SWAP#OLD#1756454837624, KISHU-USDT-SWAP#OLD#1744099741643, KLAY-USDT-SWAP#OLD#1729843697746, KNC-USDT-SWAP#OLD#1751616489497, LAT-USDT-SWAP#OLD#1661500850624, LEND-USDT-SWAP, LON-USDT-SWAP, LOOKS-USDT-SWAP#OLD#1752825833427, LRC-USDT-SWAP, MATIC-USDT-SWAP#OLD#1725436913368, MKR-USDT-SWAP#OLD#1756973195663, NFT-USDT-SWAP#OLD#1747383567979, OMG-USDT-SWAP#OLD#1721030489284, PERP-USDT-SWAP#OLD#1761294109856, RDNT-USDT-SWAP#OLD#1754035615618, REN-USDT-SWAP#OLD#1724918883931, RSS3-USDT-SWAP#OLD#1661414459519, RVN-USDT-SWAP, SC-USDT-SWAP#OLD#1668154856873, SLP-USDT-SWAP#OLD#1761293817744, SRM-USDT-SWAP#OLD#1668412990787, STORJ-USDT-SWAP#OLD#1761811783530, SUN-USDT-SWAP, SWEAT-USDT-SWAP#OLD#1749111033596, TON-USDT-SWAP, TONCOIN-USDT-SWAP, WAVES-USDT-SWAP#OLD#1706774533616, WNCG-USDT-SWAP, XCH-USDT-SWAP#OLD#1754035977753, XEM-USDT-SWAP#OLD#1669284103897, XMR-USDT-SWAP#OLD#1702973032216, YFII-USDT-SWAP#OLD#1707292873519, ZEC-USDT-SWAP#OLD#1702973512686, ZEN-USDT-SWAP#OLD#1702973632547.

Not verified: historical ctVal for delisted or `#OLD#` IDs; the seven-day/boundary overlap search may miss a later overlap for some unlisted IDs. This cannot affect the 84-listed-swap failure finding. No returns, signals, or price-change statistics were computed.
