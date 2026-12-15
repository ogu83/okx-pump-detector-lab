# Task State

## Current task
P0: scaffold and OKX data discovery (docs/coding_task/agent_prompt_1.md).

## Done
- [x] 2026-12-15: repo created, IDEA.md, CLAUDE.md, SPEC.md draft (reviewer).

## Next step
P0 handoff is in docs/coding_task/agent_result_1.md. Await agent_prompt_2.md and Oguz's decision on the section 1 amendment before P1.

## Blockers / open decisions
- SPEC.md is a draft; Oguz approves it (with any P0 feasibility amendment) before P1.

## Notes
- Development [2020-01-01, 2023-06-01); holdout [2023-06-01, 2026-12-01) is not fetched until authorized (windows decided by Oguz 2026-12-15).

## P0 progress
- Baseline committed as 5c99f63. Python 3.11 environment created, and the first guard and universe tests failed on the missing modules as expected.
- Guard and universe tests passed before the first OKX data probe. Discovery records API responses and request bounds under ignored data/discovery/.
- Observed 300-row candle pages and a 2020 REST reach for five samples. Two dated ZIPs were downloaded, hashed and reused from cache. The March funding ZIP and archive catalog show funding is unavailable for parts of development. XCH trade aggregation agreed exactly on all 1,432 traded minutes.
- Completed candle boundaries and bulk catalog checks. The public archive catalog lists older files than the landing page advertises. Reported the observed costs and limits in docs/data-discovery.md.
