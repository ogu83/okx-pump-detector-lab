# Agent Prompt 1: P0 scaffold and OKX data discovery

You are the coding agent for `okx-pump-detector-lab`. Read `CLAUDE.md`, `IDEA.md` and `SPEC.md` first. A reviewer checks your work independently and recomputes what you claim, so report only what you ran and saw. When you finish, write `docs/coding_task/agent_result_1.md` and stop.

This task is **P0** in SPEC section 10. It answers one question: can the data SPEC section 1 needs be obtained, and at what cost? It computes **no returns, no signals, no statistics on prices**.

## Hard limits for this task

- Public unsigned GETs only. No keys, no private endpoints, no websockets.
- **Never request or download any candle, trade or funding record with a timestamp at or after 2023-06-01T00:00:00Z.** Enforce this in code (task 3), not only by care.
- Probe requests may use any timestamp before 2023-06-01 (for example the earliest available bars, or bars near an instrument's listing time). At most 2 archive sample files in total, both dated before 2023-06-01.
- Rate limits: stay under half of OKX's published limit for each endpoint, with backoff on HTTP 429 and 5xx.
- Raw responses and samples go under `data/discovery/` (gitignored). Nothing in `data/` is committed.

## Tasks

1. **Baseline commit.** Commit the reviewer's files as they are (`CLAUDE.md`, `IDEA.md`, `SPEC.md`, `task_state.md`, `.gitignore`, `.hooks/`, `.claude/settings.json`, `docs/coding_task/agent_prompt_1.md`) with the message `chore: reviewer scaffold and SPEC draft`, before changing anything. Do not edit SPEC.md in this task.

2. **Package scaffold.** `pyproject.toml` (Python 3.11, package `okx_pump` under `src/`, runtime deps `pandas`, `pyarrow`, `requests`; dev extra `pytest`), `src/okx_pump/__init__.py`, a `.venv` set up with `py -3.11`, and `pytest -q` passing. You may copy and adapt code from `../okx-jev-trading-lab/src/okx_lab/market_data/` (MIT); say which files you adapted.

3. **Holdout guard, with tests.** `okx_pump.guard.assert_before_holdout(ts)` raises if a timestamp is at or after 2023-06-01T00:00:00Z. Every request builder in the discovery code calls it on the latest timestamp a request could return (for REST pagination, the `after`/`before` bounds; for archives, the file's date). Tests must cover:
   - 2023-05-31T23:59:00Z allowed;
   - 2023-06-01T00:00:00Z refused;
   - a request builder that would page past the bound refuses before any network call (use a fake session that fails the test if called).

4. **Universe filter, with tests.** A pure function that takes an instrument record and returns whether it is in the SPEC universe: USDT quote spot, USDT-settled linear perpetual swap, excluding stablecoin bases per SPEC section 1 and leveraged tokens. Test it with hand-written records, including `USDC-USDT`, `USDE-USDT`, `BTC-USDT`, `BTC-USDT-SWAP`, `BTC-USD-SWAP` (coin-margined, excluded) and a futures instrument (excluded).

5. **Discovery script** `scripts/discover_okx_data.py` that writes raw evidence under `data/discovery/` and a machine-readable summary `data/discovery/summary.json`. Then write `docs/data-discovery.md` (committed) answering:
   - **Q1 Live universe.** Counts of live instruments passing the universe filter, spot and swap separately. Is a listing time available per instrument, and in which field?
   - **Q2 Delisted instruments.** Is there any public source that lists delisted spot pairs and swaps with listing and delisting times (an endpoint state, an archive index, anything)? Show the evidence. If none exists, say so plainly.
   - **Q3 REST 1m depth.** For 10 sample instruments (BTC and ETH spot and swap, plus 3 smaller spot pairs and 3 smaller swaps, at least two of them meme or small-cap coins that pumped in 2021), using `/api/v5/market/history-candles` with `bar=1m`: the earliest 1m bar you can retrieve (does it reach 2020-01-01?), the page size, and the observed request rate you could sustain without errors.
   - **Q4 Bulk archives.** Does OKX publish historical archive files for 1m candles, trades and funding? URL patterns, granularity (daily or monthly), format, columns, whether delisted instruments appear, whether checksums are published. The predecessor lab used monthly funding archives; find its URL pattern in `../okx-jev-trading-lab/src/okx_lab/market_data/`. Download at most 2 sample files (dated before 2023-06-01; prefer 2020 or 2021 to test early coverage) and record their SHA-256.
   - **Q5 Archive vs REST agreement.** For one instrument and one sample day, compare 1m bars from the archive with REST: row counts, and how many bars match exactly on open time, OHLC and volume.
   - **Q6 Empty minutes.** Does OKX return a bar for a minute with no trades, or skip it? Show evidence from a thin instrument.
   - **Q7 Funding coverage.** Which source covers realized funding for swaps from 2019-12-25 to 2023-06-01 (archive or REST), and how far back does each go?
   - **Q8 Size and time estimates.** Estimated instrument count over the development window (live plus delisted, if knowable), total 1m bar count, compressed Parquet storage, and fetch time through the archive path and through the REST path at the rate you measured. Show the arithmetic.
   - **Q9 Feasibility and amendment.** Is SPEC section 1 feasible as written? If not, propose the smallest amendment to section 1 only (for example a shorter window, or a point-in-time top-N universe by trailing volume), with numbers. Do not apply it; Oguz decides.

6. **Commit.** Run `python -m pytest -q`, then commit your work in one or more commits. Do not push.

## agent_result_1.md (under 6 KB)

- Commit hashes, and the exact `pytest -q` summary line.
- Files created, and the files adapted from the predecessor lab.
- One short paragraph per Q1 to Q9, each with its evidence (endpoint or URL pattern, counts, hashes).
- A section "Not verified", listing anything you assumed rather than observed.
- Confirmation that no request reached 2023-06-01 or later, and how the guard proves it.

Then stop and wait for `agent_prompt_2.md`.
