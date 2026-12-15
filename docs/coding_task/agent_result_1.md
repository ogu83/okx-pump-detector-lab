# P0 handoff

- Reviewer baseline `5c99f6337253b19bd66d844253b11dc457698a6c`
- P0 implementation and report `7fabe14a839ff44c6f079c07da011bbd53724885`
- Exact pre-commit `python -m pytest -q` summary `20 passed in 1.66s`

Created `pyproject.toml`, `scripts/discover_okx_data.py`, `src/okx_pump/{__init__,guard,universe,discovery}.py`, `tests/{test_guard,test_universe}.py`, `docs/data-discovery.md` and this handoff. Updated `task_state.md` and installed the package and dev extra in a Python 3.11 `.venv`. Raw evidence, sample ZIPs and `summary.json` are under ignored `data/discovery/`. Adapted the prefix search from the predecessor's `src/okx_lab/market_data/discovery.py`. Consulted its `funding.py` and `candles.py` for schemas plus its local discovery and funding manifests for URLs. SPEC was left untouched.

**Q1.** `/api/v5/public/instruments` returned 1,249 spot and 567 swap records, all live. The SPEC filter retained 487 spot and 549 swap instruments. All had `listTime`. Of those, 141 spot and 84 swap IDs reported pre-cutoff listings.

**Q2.** The instruments endpoint returned code `51001` for `VIB-USDT` and `ANC-USDT-SWAP`. The archive catalog listed eight daily trade files for each, monthly candles for both, and monthly funding for ANC. Exchange notices identify individual delistings. No complete public source with both lifecycle timestamps was found. [VIB notice](https://www.okx.com/en-us/help/delisting-of-trading-pairs-fifteenth-batch) · [ANC notice](https://www.okx.com/en-us/help/okx-to-delist-margin-trading-savings-and-perpetual-for-luna-anc-and-mir)

**Q3.** `/api/v5/market/history-candles?bar=1m` returned 300 rows per end-of-window page. All 278 depth probes succeeded in 83.14 seconds (3.34/s). First BTC/ETH spot bars were January 2018. BTC and ETH swaps reached December 2019. DOGE spot reached July 2019. Each of those five returned January 1, 2020 bars. The other five began between July 2020 and May 2022. The report gives the ten exact UTC boundaries.

**Q4.** The archive catalog lists zipped CSVs under `static.okx.com/cdn/okex/traderecords/` with daily and monthly `candlesticks/` and `trades/` paths, monthly `swaprates/monthly/YYYYMM/{inst}-fundingrates-YYYY-MM.zip`, and daily all-swap funding. BTC spot has candle entries in January 2020 and trade entries in September 2021. Delisted IDs are represented. The catalog had no checksum field. XCH trade ZIP (2021-09-01, 29,253 rows) SHA-256 `d3359d667c8f1ef24de9d09cff18d282041ca519e6d880e94de2e9c7dd0131b2`. BTC swap funding ZIP (2022-03, 93 rows) SHA-256 `ce4fe9aaf1dfdee16e1d11cdabcbb405eb348966902950db1ca862dc86779013`.

**Q5.** The two-file quota was spent on trades and funding before earlier candle listings were confirmed. Direct candle ZIP versus REST agreement remains unverified. The XCH trade ZIP reconstructed 1,432 traded minutes from August 31 16:00 to September 1 16:00 UTC. All 1,432 matched REST exactly on open time, OHLC and base and quote volume. REST had 1,440 rows including eight flat zero-volume minutes.

**Q6.** XCH spot on May 30, 2023 had 1,440 REST rows with zero missing minutes. All 631 flat zero-volume minutes carried the previous close. The trade archive comparison also confirmed REST filled eight trade-free minutes.

**Q7.** `/api/v5/public/funding-rate-history` returned zero pre-cutoff BTC and ETH swap records. OKX documents up to three months of REST history. The BTC swap catalog lists September 2021, skips October through December, and resumes January 2022 through May 2023. The predecessor documented a partial January and a missing February settlement. The sampled March archive ran from February 28 16:00 UTC to March 31 08:00 UTC. No tested source covers the whole SPEC window. [Funding REST docs](https://www.okx.com/docs-v5/en/#public-data-rest-api-get-funding-rate-history)

**Q8.** At least 227 eligible IDs were evidenced, including two delisted IDs. The dense scenario for 225 current pre-cutoff IDs gives 223.08M bars, 7.52 GB at 33.72 B/row measured on an XCH ZSTD Parquet sample, and 61.8 REST hours at 300 rows/page and 3.34 requests/s. With 638 daily archive dates and two bundles per day, three observed catalog-size snapshots project 6.40–11.73 GB or 1.8–3.3 hours at an assumed 1 MB/s. The pre-archive REST scenario adds 14.9 hours.

**Q9.** Section 1 is infeasible as written with the tested sources. Proposed section 1 change only is to require verified funding coverage for each swap's eligible interval and retain the development dates and spot coverage. October–December 2021 alone excludes 92 calendar dates for BTC/ETH swaps. The 457-day segment from March 2022 onward and the September 2021 segment are candidates pending coverage verification.

## Not verified

- Complete historical lifecycle roster, full-universe coverage, or direct candle ZIP agreement.
- Earliest archive date for all symbols, full funding coverage for the proposed cohort, and availability of funding in the final UTC hours of May 31.
- Sustained bulk speed, full-history bar count or full-history compression. The report gives estimates and assumptions.

No candle, trade or funding records at or after June 1, 2023 UTC were fetched. REST builders require a positive pre-cutoff upper cursor, guard both supplied bounds and validate returned record timestamps. Archive builders guard the end of the entire file period. The latest logged data upper bound was 1685577599999 ms. The fake-session tests fail if a refused request reaches the network. Response hashes and both ZIP hashes were recomputed.
