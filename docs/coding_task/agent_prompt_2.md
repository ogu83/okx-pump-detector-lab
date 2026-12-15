# Agent Prompt 2: P1 Stage 0, development snapshot from the OKX daily archives

## Review of agent_result_1: PASS

The reviewer reran the suite (20 passed), read the guard, and confirmed DOGE-USDT-SWAP's first 1m bar at 2020-07-10 03:19 UTC. The report was careful and honest about what it did not verify. One gap: daily archives were probed only from September 2021. The reviewer's own catalog probes found the rest:
- `allspot-candlesticks` daily bundles exist from the **2020-01-02** file onward;
- `allswap-candlesticks` and `allswap-fundingrates` bundles start with the **2021-09-01** file, and the funding bundles have gaps (none on 2021-11-15, for example);
- a bundle holds every instrument that traded that day on a full 1-minute grid, including delisted ones (2021-05-19: 1,193 instruments, 473 USDT pairs, 379 of them not listed today; SHA-256 `f98aff1c7634d4295850177719322fdcb973c4f2483306c18ff90e251459808e`, 20,539,664 bytes);
- in that bundle, 385,920 rows (268 instrument-days) repeat an (instrument, open_time) pair, and reused tickers appear as `NAS-USDT#OLD#1681374092968`;
- pandas' default CSV reader turns the symbol `NAN` into a missing value.

**Oguz approved SPEC.md on 2026-12-15, including Amendment A1 and N = 10,000 USDT.** Read SPEC section 1 and Amendment A1 again before you start; they define this task.

## Task P1: fetch, build, verify and pin the development snapshot

No returns, no signals, no price statistics beyond the data-quality checks listed here.

### Hard limits

- **Holdout guard on file ends.** A daily file labelled D (UTC+8) covers D-1 16:00 UTC to D 16:00 UTC. Fetch only files whose whole period ends at or before 2023-05-31 16:00 UTC: the last file is labelled 2023-05-31. Enforce this with the existing guard, applied to each file's end time, and test it (label 2023-05-31 allowed, label 2023-06-01 refused before any network call).
- Public unsigned GETs only. At least 1 second between archive downloads, backoff on 429 and 5xx, resumable and idempotent: a rerun skips files whose recorded SHA-256 matches.
- Check free disk space before fetching and stop if it is under 3 times your size estimate.
- Nothing under `data/` is committed.
- You may reuse code from `../okx-jev-trading-lab/src/okx_lab/market_data/` (MIT; restored by Oguz), especially `snapshot.py` for manifests and atomic publication. Say what you adapted.

### 1. Commit the approval first

Commit the reviewer's edits to `SPEC.md` and `task_state.md`, plus this prompt, as `docs: SPEC approved by Oguz with Amendment A1 and N=10000`, before any other change.

### 2. Fetch (module `okx_pump.market_data`, CLI `python -m okx_pump.market_data fetch`)

- Spot candles: `allspot-candlesticks`, daily, file labels 2020-01-02 to 2023-05-31.
- Swap candles: `allswap-candlesticks`, daily, labels 2021-09-01 to 2023-05-31.
- Swap funding: `allswap-fundingrates`, daily, labels 2021-09-01 to 2023-05-31. Where a daily funding bundle is missing, record the gap. Do not fill it from other sources in this task.
- Take URLs from the catalog (`/api/v5/public/market-data-history`, at most 10 months per query). Raw ZIPs go to `data/raw/<product>/` with a raw manifest recording label, URL, bytes, SHA-256 and the catalog's `sizeMB`. List every label the catalog does not have.

### 3. Build (CLI `build`)

- Read CSVs with `instrument_name` as a string and NA parsing off. Keep `NAN-USDT`.
- Keep USDT spot pairs and USDT-margined swaps; apply the SPEC section 1 exclusions to the base currency. `#OLD#<ts>` IDs are kept as separate instruments.
- Duplicates: drop exact duplicate rows. If two rows share (instrument, open_time) but differ in any field, keep neither, and record the minute in a `conflicts` table. Report how many duplicates of each kind there are.
- Confirm from the data, using REST samples, which column is quote volume in USDT for spot and for swaps (`vol`, `vol_ccy`, `vol_quote`). Store it as `quote_volume`, and keep base volume too.
- Output to `data/snapshots/stage-0-dev/`:
  - `spot_candles/` and `swap_candles/` as Parquet partitioned by month: `inst_id` (string), `open_time` (int64 ms UTC), `open`, `high`, `low`, `close`, `base_volume`, `quote_volume` (float64);
  - `funding.parquet`: `inst_id`, `funding_time` (int64 ms UTC), `funding_rate`;
  - `roster.parquet`: per instrument, first and last open_time, bar count, number of bundle days present;
  - `conflicts.parquet`, `coverage.json` (missing labels per product), and `manifest.json` (SHA-256 of every output file plus the raw manifest's hash).
- Process one day at a time; never load the whole history into memory.

### 4. Verify (CLI `verify`; results in `docs/stage-0-verification.md`)

1. Re-hash every raw file against the raw manifest.
2. No row in the snapshot has open_time or funding_time at or after 2023-05-31 16:00 UTC; spot starts at 2020-01-01 16:00 UTC and swaps at 2021-08-31 16:00 UTC.
3. Per instrument-day: the number of bars out of 1,440. Report how many instrument-days are short, and the worst cases.
4. REST cross-check: 20 random (instrument, day) samples among instruments still listed, 10 spot and 10 swap, spread across years, chosen with a fixed seed you report. Compare every bar on open time, OHLC and both volumes, exactly, as decimals.
5. Funding: per month, the number of settlements present for BTC-USDT-SWAP, ETH-USDT-SWAP and two smaller swaps, against the number expected at the scheduled times, with the gaps listed.
6. Replay: rebuild from the raw files into a second directory; every output file must hash identically.

### 5. Tests (synthetic, hand-written)

Cover: the UTC+8 file window and its guard; CSV parsing of `NAN-USDT` and `#OLD#` names; the universe filter on bundle names; exact versus conflicting duplicates; quote-volume column selection; manifest hashing; and resume skipping a file whose hash matches. Run `python -m pytest -q` before every commit.

## agent_result_2.md (under 6 KB)

- Commit hashes and the exact pytest summary line.
- Files fetched and missing per product (with the missing labels), total bytes, and wall time.
- Instrument counts per year for spot and swap, and how many of them are not listed today.
- Duplicate counts (exact and conflicting), short instrument-days, and the volume column decision with its evidence.
- REST cross-check results, the funding coverage table, and the replay hashes.
- Snapshot manifest SHA-256 and output sizes.
- A "Not verified" section, and confirmation that nothing at or after 2023-05-31 16:00 UTC was fetched.

Then stop and wait for `agent_prompt_3.md`.
