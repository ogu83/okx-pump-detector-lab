# OKX data discovery (P0)

All times are UTC unless a file date is explicitly marked UTC+8. The discovery script writes raw public responses, a request log with SHA-256 hashes, and machine-readable findings to ignored `data/discovery/`. Run it from the repo root with the Python 3.11 environment installed and `python scripts/discover_okx_data.py`. The script used unsigned GETs, disabled redirects, and used endpoint-specific pacing with backoff. OKX's page, catalog and candle/funding endpoints were checked independently. No return, signal or price statistic was produced.

## Q1. Live universe

`GET /api/v5/public/instruments` returned 1,249 spot records and 567 swap records. All were live. The SPEC filter retained 487 spot pairs and 549 linear USDT-settled perpetuals. All 1,036 had a nonempty Unix-ms `listTime`. Of these, 141 spot pairs and 84 swaps report a listing time before the development cutoff. That is a count of current IDs with earlier listing metadata. The `expTime` field was empty for all eligible live instruments. [OKX instruments API](https://www.okx.com/docs-v5/en/#public-data-rest-api-get-instruments)

## Q2. Delisted instruments

The open-instruments inventory exposed no historical state, and exact lookups of `VIB-USDT` and `ANC-USDT-SWAP` both returned OKX code `51001` (instrument ID does not exist). The archive catalog listed eight daily trade files each for VIB spot (February 1 to 8, 2022) and ANC swap (May 1 to 8, 2022). It also listed monthly 1m candle files for both and monthly funding files for ANC. Exchange notices give execution times, including February 15, 2022 at 08:00 UTC for VIB spot and May 13, 2022 for ANC perpetual. Separate listings and delisting announcements can help reconstruct lifecycles. The catalog returns file dates rather than lifecycle timestamps. No complete public roster with both listing and delisting timestamps was found. Reused IDs also need separate lifecycles. OKX announced the end of the original LUNA spot pair and the current instrument endpoint reports a later listing for the same symbol. [VIB delisting](https://www.okx.com/en-us/help/delisting-of-trading-pairs-fifteenth-batch) · [ANC swap delisting](https://www.okx.com/en-us/help/okx-to-delist-margin-trading-savings-and-perpetual-for-luna-anc-and-mir) · [LUNA ticker change](https://www.okx.com/en-us/help/terra-terrausd-ticker-change) · [Archive API](https://www.okx.com/docs-v5/en/#public-data-rest-api-get-historical-market-data)

## Q3. REST 1-minute depth

`GET /api/v5/market/history-candles?bar=1m` returned 300 rows per end-of-window request for all ten instruments. The `after` cursor asks for earlier records. To locate the first retrievable minute, the script binary-searched for the first nonempty prefix and repeated the adjacent empty/nonempty probes. The January 1 column records whether a request bounded to that UTC date returned candles. DOGE and SHIB were selected as examples from the 2021 meme rally. [OKX candle API](https://www.okx.com/docs-v5/en/#order-book-trading-market-data-get-candlesticks-history) · [CoinGecko Q2 2021 report](https://assets.coingecko.com/reports/2021-Q2-Report/CoinGecko-2021-Q2-Report.pdf#page=22)

| Instrument | First retrieved UTC | January 1, 2020 |
| --- | --- | --- |
| BTC-USDT | 2018-01-11 11:12 | 300 rows |
| ETH-USDT | 2018-01-11 11:12 | 300 rows |
| DOGE-USDT | 2019-07-18 08:59 | 300 rows |
| SHIB-USDT | 2021-05-08 05:40 | empty |
| XCH-USDT | 2021-05-03 18:00 | empty |
| BTC-USDT-SWAP | 2019-12-16 06:09 | 300 rows |
| ETH-USDT-SWAP | 2019-12-25 00:00 | 300 rows |
| DOGE-USDT-SWAP | 2020-07-10 03:19 | empty |
| SHIB-USDT-SWAP | 2021-05-09 05:44 | empty |
| LUNA-USDT-SWAP | 2022-05-28 13:56 | empty |

The 278-request candle depth batch succeeded 278/278 in 83.14 seconds (3.34 requests/s), including pacing and latency. The configured interval was 0.23 seconds, below half of OKX's 20 requests per two seconds limit. This was a sequential probe including single-row boundary queries. The 300-row rate used for sizing is an extrapolation.

## Q4. Bulk archives

The public catalog `/api/v5/public/market-data-history` listed ZIPs by product, symbol and UTC+8 file date. The following patterns are relative to `https://static.okx.com/cdn/okex/traderecords/`. The catalog appended `?v=1001` to the reported URLs. [OKX Archive API](https://www.okx.com/docs-v5/en/#public-data-rest-api-get-historical-market-data)

| Product | Catalog evidence and URL patterns | CSV columns |
| --- | --- | --- |
| 1m candles (module 2) | Daily `candlesticks/daily/YYYYMMDD/{inst}-candlesticks-YYYY-MM-DD.zip` and monthly `candlesticks/monthly/YYYYMM/{inst}-candlesticks-YYYY-MM.zip`. BTC spot listed January and February 2020. BTC swap returned no files for those months and listed September/October 2021. Daily spot and swap files listed May 22 to 31, 2023. VIB spot and ANC swap appeared in monthly listings. | `instrument_name,open,high,low,close,vol,vol_ccy,vol_quote,open_time,confirm` from the predecessor's parser. A candle ZIP was not opened in P0. |
| Trades (module 1) | Daily `trades/daily/YYYYMMDD/{inst}-trades-YYYY-MM-DD.zip`. The monthly pattern `trades/monthly/YYYYMM/{inst}-trades-YYYY-MM.zip` was listed for BTC spot in September 2021. The January 1, 2020 and August 31, 2021 BTC spot daily catalog probes were empty.. VIB spot and ANC swap appeared in daily listings. | Observed `instrument_name,trade_id,side,price,size,created_time`. |
| Funding (module 3) | Monthly `swaprates/monthly/YYYYMM/{inst}-fundingrates-YYYY-MM.zip`, matching the predecessor's recorded URLs. The daily all-swap catalog also listed `swaprates/daily/YYYYMMDD/allswap-fundingrates-YYYY-MM-DD.zip` for May 30, 2023. ANC swap appeared in monthly listings. | Observed `instrument_name,funding_rate,funding_time`. |

The landing page gives July 2023 for candles and March 2022 for funding. The earlier catalog entries directly contradict those dates as universal lower bounds. The API guide says coverage varies by instrument, date and module during backfill. File entries supplied filenames, URLs and rounded sizes, with no publisher checksum field. P0 generated SHA-256 from the two downloaded ZIPs. Confirmation of every listed URL's contents remains pending. [OKX historical data landing page](https://www.okx.com/historical-data) · [OKX Archive API](https://www.okx.com/docs-v5/en/#public-data-rest-api-get-historical-market-data)

| Sample | Downloaded bytes | CSV rows | SHA-256 |
| --- | ---: | ---: | --- |
| XCH-USDT trades, September 1, 2021 (UTC+8) | 341,860 | 29,253 | `d3359d667c8f1ef24de9d09cff18d282041ca519e6d880e94de2e9c7dd0131b2` |
| BTC-USDT-SWAP funding, March 2022 (UTC+8) | 1,403 | 93 | `ce4fe9aaf1dfdee16e1d11cdabcbb405eb348966902950db1ca862dc86779013` |

## Q5. Archive versus REST agreement

The direct candle ZIP comparison remains unverified. The two-file quota was spent on a 2021 trade tape and a realized funding ZIP before the earlier candle listings were confirmed. As a cross-check, P0 reconstructed XCH-USDT one-minute bars from the trade tape labeled September 1, 2021 (August 31 16:00 to September 1 16:00 UTC). Trades were ordered by timestamp and trade ID. Base volume summed size, and quote volume summed price times size. REST gave 1,440 bars and the trade archive produced 1,432 traded minutes. All 1,432 matched exactly in open time, OHLC and both volume fields under decimal comparison. The eight REST-only minutes were flat with zero volume.

## Q6. Empty minutes

On May 30, 2023 UTC, XCH-USDT returned all 1,440 REST minutes. Of these, 631 had zero base and quote volume and flat OHLC equal to the previous close. Examples start at 00:01, 00:02 and 00:05 UTC. For the independent trade-tape day in Q5, all eight REST-only minutes had the same behavior. These checks show OKX fills at least some trade-free minutes for XCH. They do not establish that every instrument has a continuous minute grid.

## Q7. Funding coverage

The guarded `/api/v5/public/funding-rate-history` requests for BTC and ETH USDT swaps used a latest bound in development and each returned zero rows. The documented REST retention is up to three months relative to the query date. No unbounded recent funding query was made. For BTC, the monthly catalog listed no files in the 2019/2020 probes, listed September 2021, skipped October through December 2021, and listed January 2022 through May 2023. The predecessor also recorded a downloaded September 2021 ZIP, a January 2022 backfill beginning January 16 at 16:00 UTC, and one missing February 2022 settlement. The March ZIP sampled here contained 93 settlements from February 28 at 16:00 UTC to March 31 at 08:00 UTC. Thus archives are the demonstrated source of development funding, with gaps. They do not supply the full SPEC range. The end needs review too. If the May ZIP uses the observed UTC+8 boundary, May 31 at 16:00 UTC falls in the June ZIP, which overlaps the sealed period. No June file was requested. [OKX funding REST API](https://www.okx.com/docs-v5/en/#public-data-rest-api-get-funding-rate-history) · [OKX Archive API](https://www.okx.com/docs-v5/en/#public-data-rest-api-get-historical-market-data)

## Q8. Size and time

There are at least 227 distinct evidenced eligible IDs, comprising 225 current IDs with pre-cutoff listings plus VIB spot and ANC swap. Three representative daily `ANY` candle catalog queries per product returned one `allspot` or `allswap` ZIP each. The index exposes aggregate file sizes. It does not enumerate bundle constituents. The full development count remains unknown.

- **Bar and storage scenario.** The development window is 1,247 days, or 1,795,680 minutes. A dense grid from the later of January 1, 2020 and each current ID's recorded listing time gives 130,725,608 spot + 92,350,437 swap = 223,076,045 projected rows. The calculation caps each known lifecycle at the holdout boundary and excludes delisted IDs, gaps, earlier incarnations of reused tickers and warm-up. The XCH REST sample wrote 1,440 rows to an in-memory ZSTD Parquet file of 48,554 bytes (33.72 B/row for seven 64-bit columns). At that density, 223,076,045 × 48,554 / 1,440 is about 7.52 GB. Compression and lifecycle assumptions dominate this estimate.
- **REST scenario.** 223,076,045 / 300 is about 743,587 full pages, or 61.8 hours at 3.3438 requests/s. A hybrid that starts daily archives at the September 1, 2021 UTC+8 file would budget 53,684,653 earlier survivor bars / 300 / 3.3438, or 14.9 hours of REST. Earlier spot archives can reduce that budget where available. These times exclude retries, validation and operational overhead.
- **Daily bulk scenario.** September 1, 2021 through May 31, 2023 has 638 file dates. Two bundles a day would take 1,276 GETs. The spot and swap bundles totaled 18.21 MB on September 1, 2021, 18.39 MB on May 1, 2022 and 10.03 MB on May 30, 2023. At those sampled size bounds, 638 × 10.03–18.39 MB is 6.40–11.73 GB. At an assumed sustained 1 MB/s the payload takes about 1.8–3.3 hours. At the single 341,860-byte XCH ZIP's observed transfer-plus-latency rate (1.42 seconds, about 0.24 MB/s), the same arithmetic gives about 7.4–13.6 hours. One second between starts imposes a separate floor of about 21 minutes. Bulk throughput and availability for the unprobed dates were not measured. Any UTC tail missing from safely dated archives needs REST, as do earlier uncovered bars. Funding is a separate acquisition.

## Q9. Feasibility and section 1 amendment

The tested OKX public sources cannot supply SPEC section 1 as written. BTC swap 1m bars reach December 2019, but realized funding was not located for 2019 or 2020 and the September 2021 archive is followed by a three-month gap. A complete historical lifecycle roster also remains unverified.

The smallest amendment I propose is to qualify the section 1 funding requirement. Keep the UTC windows, spot universe and existing eligibility rules, and admit swaps only in instrument-specific intervals with verified realized funding coverage. An entry and exit must be contained in one verified interval. Treat missing settlements as unknown, and preserve instruments that later delisted wherever coverage is verified. For BTC and ETH, September 2021 and March 2022 onward are candidate intervals based on the predecessor evidence and the March sample. October through December 2021 alone removes 92 calendar dates for those swaps. March 1, 2022 to June 1, 2023 spans 457 days, with final-day coverage still to verify. This keeps September 1 to 14 available as a candidate interval in the first half of section 7, subject to funding/roster verification and all gates. Starting the entire development window in March would leave that fixed first half empty. The exact instrument count and eligible intervals must be measured before evaluating. SPEC was left untouched.
