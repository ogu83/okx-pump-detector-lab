# CLAUDE.md

Guidance for Claude Code in this repository.

## What this is
An offline research lab that asks one question: can early detection of a pump or dump on OKX, from public market data alone, make money after fees, slippage and reaction delay? It ports the 2019 binancePump detector idea to OKX and gives it its first honest profit test. Motivation in [IDEA.md](IDEA.md); the approved design is in [SPEC.md](SPEC.md). It follows the methods of the predecessor lab `../okx-jev-trading-lab` (closed FAIL 2026-12-15), whose MIT code may be copied and adapted.

## Session start
Run `pwsh .hooks/compaction_restore.ps1` (prints task_state.md) and continue from "Next step". Update task_state.md after every significant step.

## Workflow
- A coding agent implements; a reviewer verifies. Handoff is file based in `docs/coding_task/`: the reviewer writes `agent_prompt_{n}.md`, the agent answers with `agent_result_{n}.md` and stops. Do only what the current prompt authorizes.
- Thin slices, tests first for logic. Hand-computed synthetic fixtures for every formula.
- A stage starts only after the previous stage's gate passes and Oguz approves it in chat.

## Hard rules (research honesty)
- Every signal parameter, cost, baseline, gate and selection rule is fixed in SPEC.md **before** any event return is computed. No changes after seeing results. One development round; failure is terminal.
- **Holdout is sealed.** No code path may read, summarize or plot holdout-period prices until the holdout gate is authorized. Data discovery may record coverage metadata only.
- Point in time only: a decision at minute t uses data with close time <= t. The universe and liquidity filter are point in time too; include delisted instruments for the time they traded.
- Report every result net of fees, modelled slippage, reaction delay and funding, with the assumptions next to the number. Always compare against the random-entry baseline with the same costs.
- Pin every snapshot by SHA-256; every evaluation must replay offline byte for byte.

## Hard rules (money and keys)
- No order placement, no private endpoints, no exchange keys. Public unsigned GETs and public websockets only.
- Never organize, join or promote a pump. The lab only reacts to public market data.
- Keys, if ever needed later, live only in `.env` (gitignored). Never print, log or commit them.

## Environment
- Windows 10, Python 3.11 via `py -3.11`; venv at `.venv/`.
- Print ASCII only in scripts (cp1252 console). No em dashes in docs; use semicolons or commas.
- Respect OKX public rate limits with backoff; never hammer endpoints.

## Hooks
- `.hooks/test_gate.ps1` (PostToolUse): runs pytest after any `git commit`.
- `.hooks/compaction_save.ps1` (PreCompact): timestamps task_state.md.

## Git
- Default branch `main`. Private until results are worth publishing. Commit only after a passing `python -m pytest -q`. `docs/coding_task/` is tracked (the handoff log is part of the record).
