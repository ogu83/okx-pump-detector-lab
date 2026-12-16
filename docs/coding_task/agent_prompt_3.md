# Agent Prompt 3: P1b, volume layer under Amendment A2

## Review of agent_result_2: PASS on acquisition and pinning; volume columns unusable

The reviewer reran the suite (32 passed) and confirmed both manifests hash to `f7dad6b5c1cdf6d68748f38c977e6408a6b53acde634a182047f59ccca1032ab`. The acquisition, guard, duplicate handling, funding gap reporting and replay are accepted. Commit `cffc578` (gated N = 1,000 USDT) stands; never write N = 10,000 as the gated size.

Two findings:

1. **The REST "mismatches" are a comparison artifact.** The archives store prices as binary-float expansions (`27332.799999999999272404`). Your exact decimal-string comparison could never match them. The reviewer parsed the raw ZIPs independently and compared as floats: BTC-USDT-SWAP label 2023-05-24 matched REST OHLC on 100 of 100 minutes; GRT-USDT label 2021-12-20 matched on 100 of 100. Your report should have tried float equality before calling OHLC discrepant.
2. **Swap volume is missing from the snapshot.** The builder maps swap base volume to `vol_ccy`, which is always `None`, so the snapshot has null base and quote volume on every swap bar and the contract count (`vol`) is lost. The archive `vol` for swaps is contracts: BTC-USDT-SWAP `vol 63293` equals REST `vol 63293`, `volCcy 632.93` (ctVal 0.01).

**Oguz approved Amendment A2 on 2026-12-16.** Read SPEC section 1, Amendment A2, before you start; it defines this task.

## Task P1b: build the A2 volume layer and infer ctVal

No returns, no signals, no price-change statistics. Volumes and contract sizes only.

### Hard limits

- Offline from the pinned raw ZIPs in `data/raw/` (verify their hashes against the raw manifest first). Network is allowed only for: one call to the public SWAP instruments endpoint, and REST `history-candles` samples with record cutoff before 2023-05-31 16:00 UTC. Public unsigned GETs, a generic User-Agent, at least 0.3 s between calls.
- Do not modify or delete `data/snapshots/stage-0-dev/` (v1 stays as the record of P1). Nothing under `data/` is committed.
- The holdout guard still applies to every bar you write.

### 1. Amendment already committed

The reviewer committed `SPEC.md`, `task_state.md` and this prompt. Start from that commit.

### 2. Pinned contract sizes

- Fetch today's SWAP instruments once; save the raw JSON to `data/reference/swap-instruments-<UTC date>.json` and record its SHA-256 in the new manifest. Extract `ctVal`, `ctValCcy`, `ctType`, `settleCcy` for USDT-margined linear swaps.
- Cross-check: for 10 listed swaps (seed 20261216) pick one development day each and compare REST `volCcy / vol` with the pinned ctVal on all nonzero minutes. Report matches per sample.

### 3. ctVal inference for delisted and `#OLD#` IDs

- Declare at most three inference rules in code (for example, from the ratio of same-base spot base volume to swap contracts over overlapping days, snapped to the observed set of ctVal values) **before** running any of them. Commit the rule code before the evaluation run.
- Evaluate every rule on all listed swaps that have a same-base spot pair with overlapping development days. Report, per rule: number evaluated, exact hits, and every miss (instrument, true ctVal, inferred ctVal).
- A rule qualifies only with zero misses. If more than one qualifies, use the first declared. Apply it to the 82 delisted and `#OLD#` IDs; IDs with no same-base spot pair are excluded and listed.
- **If no rule qualifies, stop after step 3**, build nothing further, and report. Oguz decides the next step.

### 4. Build snapshot v2 (CLI `build-v2`)

To `data/snapshots/stage-0-dev-v2/`, same partitioning as v1, from the raw ZIPs with the v1 dedup and conflict rules unchanged. Columns: `inst_id, open_time, open, high, low, close, contracts` (swap only, null for spot), `base_volume, quote_volume, ctval_source` (swap only: `published`, `inferred:<rule>` or null), exactly per A2:
- spot: `base_volume = vol`, `quote_volume = vol * (high + low + close) / 3`;
- swap: `base_volume = vol * ctVal`, `quote_volume = base_volume * (high + low + close) / 3`; excluded IDs are omitted from v2 and listed in the manifest.

Copy funding, roster and conflicts from v1 with their hashes. Write a SHA-256 manifest and replay the v2 build offline into a second directory; all files must match byte for byte.

### 5. Verify (CLI `verify-v2`)

- Null counts of `quote_volume` per product (expected 0 outside excluded IDs).
- REST check on 10 spot and 10 swap listed instrument-days (seed 20261216, at least two per calendar year present): OHLC float equality count; for volume, the median and 99th percentile of `|q_A2 / REST volCcyQuote - 1|` over nonzero minutes. The reviewer saw about 0.1% on GRT-USDT; report what you measure, without a pass threshold.
- Totals: development quote volume per product per year, and the share from inferred-ctVal IDs.

### 6. Tests (write first)

Synthetic fixtures for: typical-price quote volume (spot and swap), ctVal lookup, each inference rule on hand-built spot and swap series (including a case where it must fail), exclusion of IDs with no spot pair, and float-equality comparison of binary-float strings (`"27332.799999999999272404"` equals `27332.8`).

### 7. Handoff

`docs/coding_task/agent_result_3.md`, under 6 KB: commits, test summary, ctVal cross-check, the inference table per rule (misses listed), the chosen rule or the stop, excluded IDs with their bar share, v2 manifest and replay hashes, REST volume error figures, and what you did not verify. Update `task_state.md` and `docs/stage-0-verification.md` (a short v2 section).
