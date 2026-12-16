# Agent Prompt 6: P2b, engine fixes before P3

## Review of agent_result_5: NOT READY for P3

Tests 55 passed, the real snapshot was untouched, and the module layout is right. The reviewer read every engine module and accepts:
- signal and `B_L` after `a3d17e0`;
- eligibility, including A3 spot-pair liquidity;
- slippage, fees, entry, exit and gap exits;
- the bootstrap (matches C7);
- concentration, concurrency, the selection tie-break and the gates.

Your C6 and C8 interpretations are accepted. The C5 interpretation is accepted too: an off-grid record does not stand in for a missing nominal slot.

Three findings block P3.

### F1. Funding timing is wrong at slot boundaries (correctness)

`trades.funding_credit` is called with bar **open** times, and `selected` keeps only records at or before the exit time. Records arrive seconds after the slot: 2023-05-31 08:00:11, for example. The reviewer ran the function directly with a record at slot + 11 s and rate 0.001, for a short:

| Case | C5 expects | Code returns |
| --- | --- | --- |
| A: exit bar opens slot - 1 min (closes at the slot) | 0.001 | 0.0 |
| B: exit bar opens at the slot (closes slot + 1 min) | 0.001 | None (event dropped) |
| C: entry bar opens slot - 1 min (closes at the slot), exit later | 0.0 | 0.001 |

C5 is now sharpened in SPEC (reviewer commit): close times, and each record within [slot, slot + 60 s] is dated at its slot. Fix it, and add these three cases as tests with exactly these expected values. Add two more tests:
- an off-grid record credited at its own time;
- a missing slot that drops the event.

### F2. P3 runtime is unbounded (performance)

The reviewer timed the baseline: `execute` called on each of about 19,900 candidate minutes costs **0.38 s per event per cell**. That is 3.3 h at 2,000 events per cell and 8.4 h at 5,000, before anything else. The synthetic month had ten injected surges, so its projection says nothing about this. `bars.fill_gaps` also loops over every row in Python whenever an instrument has a single gap, and real data has gaps (1,586 short spot instrument-days).

- Compute the net return of **every** minute as a potential signal once per (instrument, H, direction, slippage factor), as arrays. Include the drop reasons (missing entry, window end, missing exit, funding gap) as masks, and the gap-forced exit. Baseline candidate returns then come from array slicing. Keep `execute` as the reference implementation.
- **Equivalence test:** on a random fixture with ≤5-minute fills, broken gaps, funding with late, missing and off-grid records, and a window end, the vectorized nets and drop masks must equal `execute` at every minute (nets to 1e-12, masks exactly), for spot long and swap short, H 15 and 60.
- Vectorize `fill_gaps`, with a test that its output equals the current implementation on a gapped fixture.

### F3. The fade path was never run end to end

No swap event fired in the synthetic run. Add an end-to-end fixture through `evaluate.run` that produces fade events. It needs at least:
- one spot pair;
- one fade event spanning a funding slot, with a late record;
- one fade event dropped by a missing slot;
- one swap minute ineligible because its spot pair is missing.

Assert the report's events count, its dropped counts and the net of the slot-spanning event, all against values you hand-compute in the test.

## Realistic timing

Rebuild the synthetic month with load closer to the real data:
- at least 2,000 injected surges in each of spot and swap, spread across instruments;
- broken and short gaps on about 1% of instrument-days;
- funding records 0 to 30 s late.

Report the per-stage time (load, eligibility and signals, trades, baseline scoring, seeds, bootstrap). Report the projection for 41 spot months and 21 swap months, with the context reload counted. **The projection must be at most 6 hours;** optimize until it is.

## Limits (unchanged)

- Synthetic data only; the real snapshot is never passed to signal, trade or metric code.
- Tests first.
- Commit only after a passing `python -m pytest tests/ -q`.

## Handoff

Write `docs/coding_task/agent_result_6.md`, under 6 KB. Include:
- commit hashes and the exact test summary;
- the F1 table rerun on your fixed code;
- the equivalence test sizes (minutes compared, events) and the result;
- the per-stage timing table and the projection;
- anything still ambiguous;
- what you did not verify.

Update `task_state.md`.
