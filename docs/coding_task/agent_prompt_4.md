# Agent Prompt 4: P1c, snapshot v2 under Amendments A2 and A3

## Review of agent_result_3: PASS (correct stop)

Tests 35 passed; the rule was frozen in `604e9bf` before the evaluation, and the stop followed the prompt. The reviewer reproduced the BTC miss independently: on label 2021-09-01, the median of spot base volume / swap contracts over 1,440 minutes was 0.00146, so swap coin volume was about 6.9 times spot and the rule snapped to 0.001. Ten-fold misses are structural, so no further inference rules will be tried. The ctVal REST cross-check (10 of 10 instruments exact) is accepted.

One note: the prompt allowed up to three predeclared rules and you declared one. That was allowed, but say so when you use less of a budget than offered.

**Oguz approved Amendment A3 on 2026-12-16.** It replaces A2 clauses 4 to 6: no ctVal in evaluation; swap surge on contracts; swap liquidity from the same-base spot pair's A2 quote volume. Read SPEC section 1, Amendments A2 and A3, before you start. Gated N stays 1,000 USDT.

## Task P1c: build, replay and verify snapshot v2

No returns, no signals, no price-change statistics.

### Hard limits

- Offline from the pinned raw ZIPs (verify hashes against the raw manifest first). Network only for the REST volume samples in step 3, with record cutoff before 2023-05-31 16:00 UTC; public unsigned GETs, generic User-Agent, at least 0.3 s between calls.
- Do not modify `data/snapshots/stage-0-dev/`. Nothing under `data/` is committed. The holdout guard applies to every bar written.
- The reviewer committed `SPEC.md`, `task_state.md` and this prompt; start from that commit.

### 1. Build v2 (CLI `build-v2`)

To `data/snapshots/stage-0-dev-v2/`, same partitioning and the same dedup and conflict rules as v1.
- Spot columns: `inst_id, open_time, open, high, low, close, base_volume, quote_volume` with `base_volume = vol` and `quote_volume = vol * (high + low + close) / 3`, for every spot row.
- Swap columns: `inst_id, open_time, open, high, low, close, contracts` with `contracts = vol`. No swap quote or base volume.
- `spot_pair.parquet`: for each swap ID, the intervals `[start, end)` of open times where exactly one spot ID with the same base symbol (base before `-USDT`, `#OLD#` suffix ignored on both sides) has a bar, with that spot ID. Minutes where zero or several candidates have bars are absent. Build intervals from bar presence, not roster first/last times.
- Copy funding, roster and conflicts from v1 with their hashes. SHA-256 manifest, then an offline replay into a second directory; all files byte-identical.

### 2. Counts (in the verification output)

- Null `quote_volume` count for spot (expected 0) and null `contracts` count for swap (expected 0).
- Swap IDs with no spot pair at any minute, with bars; compare with the 22 IDs and 8,415,017 bars found in P1b and explain any difference.
- Swap minutes with zero spot candidates and with several candidates, overall and for the 82 unlisted IDs.
- Development spot quote volume per year.

### 3. REST volume check

10 listed spot instrument-days (seed 20261216, at least two per calendar year present): OHLC float equality count, and the median and 99th percentile of `|quote_volume / REST volCcyQuote - 1|` over nonzero minutes. For 5 listed swap instrument-days, `contracts` equals REST `vol` count. Report what you measure; no pass threshold.

### 4. Tests (write first)

Synthetic fixtures for: typical-price quote volume; contracts carried unchanged; spot-pair intervals with a single candidate, no candidate, two overlapping candidates (`X-USDT` and `X-USDT#OLD#...`), a gap in the spot bars, and an `#OLD#` swap mapped to a plain spot ID; the guard on v2 output.

### 5. Handoff

`docs/coding_task/agent_result_4.md`, under 6 KB: commits, test summary, v2 manifest and replay hashes, counts from step 2, REST figures, what you did not verify. Update `task_state.md` and add a short v2 section to `docs/stage-0-verification.md`.
