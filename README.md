# OKX Pump Detector Lab: can you profit from detecting pumps early?

An offline event study of a simple question: if you detect a crypto pump on OKX from public minute data and react one minute late, can you make money after taker fees, slippage and funding? It ports the idea of a 2019 Binance pump detector ([ogu83/binancePump](https://github.com/ogu83/binancePump)), which flagged pumps but was never tested for profit. Every rule was fixed before any result was seen. **The answer was no.** This repo publishes the result, the method and the code.

## Results

| Stage | What was traded | Cells | Best result | Verdict |
|---|---|---|---|---|
| 1 | Buy the pump on spot (continuation) | 8 | Mean −1.6% per trade, 31% winners | **FAIL** |
| 1 | Short the pump on the perpetual (fade) | 8 | Mean −0.7% per trade, 45% winners | **FAIL** |
| 1d | Short only big pumps, optionally after a 3% drop from the peak | 4 | Pumps of 20%+, immediate short: mean −0.05%, median +0.66%, 54% winners, beat 983 of 1,000 random baselines | **FAIL** |

What the numbers say:

- **Buying a pump you saw one minute late loses money.** Every continuation cell lost 1.6% to 5.3% per trade; pumps tend to reverse within the next 15 to 60 minutes.
- **Shorting the pump is close to break-even, and costs decide it.** Fade cells won 44% to 49% of trades (one at 43.6%). With slippage cut from 0.25 to 0.10 of the bar range they reached 50% to 53% winners, but the mean stayed negative in every cell. With 0.50, nothing beat a single random baseline.
- **You cannot short the pumps that crash hardest.** The violent pumps are mostly on small spot-only coins; only coins with a perpetual swap can be shorted, and those move less.
- **Waiting for the rollover did not help.** Entering only after a 3% drop from the post-signal peak improved the 10% cell slightly and made the 20% cell clearly worse.
- **The one near miss is not evidence.** Shorting 20%+ pumps immediately had a positive median and beat 983 of 1,000 baselines, but its mean, total and first half were negative, on 237 trades, and it was one of four cells designed after seeing Stage 1. By the pre-registered rules it is final and was not re-tuned.

Details: [Stage 1 result](docs/stage-1-result.md) | [Stage 1d proposal](docs/stage-1d-proposal.md) | [Stage 1d result](docs/stage-1d-result.md) | [Spec](SPEC.md) | [Idea and background](IDEA.md)

## The method

- **Signal:** at the close of minute t, the L-minute return is at least theta and the L-minute volume is at least 5 times its 7-day median for that window length. Grid: L in {5, 15} minutes, theta in {5%, 10%}, hold H in {15, 60} minutes, a 120-minute cooldown per instrument.
- **Execution:** entry at the close of the next minute (one full minute of reaction), exit H minutes later. Taker fees (0.10% spot, 0.05% swap per side), adverse slippage of max(0.10%, 0.25 x the bar's high-low range) per side, and realized funding at actual settlement times.
- **Liquidity scaled to order size:** an instrument is eligible only if it trades at least 10 times the 1,000 USDT order per hour and per surge minute, with 7 days of history and no broken data gaps. Larger sizes (10,000 and 100,000 USDT) were reported as information only.
- **No survivorship bias:** delisted instruments are included for the time they traded (82 of 166 USDT swap IDs).
- **Random-entry baseline:** each cell was compared with 1,000 seeded schedules of random entries on the same instruments, within 7 days of each real signal, with the same costs.
- **Pre-registered gates:** at least 200 events, positive mean, positive day-block bootstrap 95% lower bound, beat at least 951 of 1,000 random seeds, no single coin above 25% of the total, positive in both halves of the period. One development round per stage.
- **A sealed holdout.** Data from 2023-06-01 onward was never fetched. It would have been used only to confirm a development pass.
- **Reproducible runs.** The input snapshot is pinned by SHA-256 manifest, and both gated runs were replayed offline with byte-identical reports.
- **Independent verification.** A separate reviewer recounted data properties, re-implemented the trade model and the rollover entry independently (0 mismatches on tens of thousands of synthetic cases), and ran the gated replays.

The code was written by AI coding agents and checked by an AI reviewer through file-based handoff (`docs/coding_task/`), with the human approving every spec, amendment and gate decision.

## Data

| Item | Value |
|---|---|
| Venue | OKX public archives and unsigned public REST endpoints |
| Instruments | USDT spot pairs and USDT-margined perpetual swaps, excluding stablecoin bases and leveraged tokens |
| Bars | 1-minute candles; swap funding settlements |
| Development | [2020-01-01, 2023-06-01) UTC; swaps from 2021-09 (the earliest complete OKX archive) |
| Holdout (never fetched) | [2023-06-01, 2026-12-01) UTC |

Spot quote volume after 2021-08-31 and swap liquidity are derived as described in SPEC amendments A2 and A3 (the archives dropped those fields).

## Layout

```
src/okx_pump/
  market_data*.py      Stage 0: fetch public archives, build, verify and pin the snapshot (v1 and v2)
  universe.py          instrument roster and exclusions
  bars.py, loader.py   minute bars, gap filling, development-window guard
  eligibility.py       point-in-time liquidity rules
  signal.py            pump signal, volume baseline and cooldown
  trades.py            execution, slippage, fees, funding, rollover entry
  baseline.py          random-entry baseline
  metrics.py           per-cell metrics and day-block bootstrap
  selection.py         selection rule and gates
  evaluate.py          Stage 1 evaluator (16 cells); evaluate_1d.py for Stage 1d (4 cells)
scripts/               discovery, benchmark and report scripts
tests/                 pytest suite on hand-computed synthetic fixtures
docs/coding_task/      the agent prompts and results, in order
task_state.md          running log of every decision
```

`data/` and `runs/` are not in the repo. The raw archives are about 20 GB.

## Reproduce

Python 3.11:

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"     # .venv/bin/python on Linux/macOS
python -m pytest -q
```

Rebuild the data and run the evaluations:

```bash
python -m okx_pump.market_data fetch        # public archives into data/raw
python -m okx_pump.market_data build        # v1 snapshot data/snapshots/stage-0-dev
python -m okx_pump.market_data build-v2     # v2 snapshot data/snapshots/stage-0-dev-v2 (needs v1)
python -m okx_pump.market_data verify-v2    # offline replay and checks
python -m okx_pump.evaluate --snapshot data/snapshots/stage-0-dev-v2 --out runs/p3-dev --n-usdt 1000
python -m okx_pump.evaluate --stage 1d --snapshot data/snapshots/stage-0-dev-v2 --out runs/s1d-dev --n-usdt 1000
```

The Stage 1 run takes about 4.5 hours (plan for 10 GB of RAM or more); Stage 1d takes about 30 minutes and 13 GB. The pinned manifest SHA-256 is `b350b8929f450ed974efe49881f05a548d133fb1aeac81fc5b81cff3c9637300`; a fresh fetch can differ if OKX revises its archives.

## Safety and ethics

No trading code path exists: no orders, no keys, public unsigned data only. This project studies pumps as a market phenomenon; it never organizes, joins or promotes one.

## Disclaimer

Research only, not financial advice. Nothing here is a recommendation to trade.

## License

[MIT](LICENSE).
