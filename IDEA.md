# OKX Pump Detector Lab: Can You Profit From Detecting Pumps Early?

## Problem Statement

How might we detect a pump or dump on OKX early enough, from public market data alone, to enter and exit at a profit after fees, spread and realistic slippage, and prove or kill that cheaply with an offline event study before building anything live?

## Why this, after okx-jev-futures-trading-lab

The [OKX Jev trading lab](okx-jev-futures-trading-lab) closed with three honest FAILs (2026-12-15). The common cause: the edges were small (about 0.1 to 0.3% per trade) and about 0.14% of round-trip costs ate them. Oguz saw the same thing on Binance with CatBoost in 2019: even a model that beats the market cannot beat the commissions at retail fee tiers.

Pumps change the scale of the problem. A pump moves 10 to 50% in minutes, so fees stop being what decides the outcome. What decides it is **latency, slippage and adverse selection**. That makes this a genuinely different hypothesis, not a fourth variation of the same one.

## Background: what already exists

| Source | What it shows |
| --- | --- |
| [ogu83/binancePump](https://github.com/ogu83/binancePump) (2019, 56 stars, Python) | Oguz's own detector. Listens to the Binance all-tickers websocket and flags symbols whose price change and volume change between updates both exceed a threshold (0.05%), ranked by tick count, total and relative price change, and volume change. Ran as a Telegram bot. **It detects a pump in progress; it does not predict one, and it was never backtested for profit.** |
| Kamps and Kleinberg 2018, "To the moon" (Crime Science) | Rule-based pump detection from price and volume spikes on candles; the detection rule template. |
| Xu and Livshits 2019, "The Anatomy of a Cryptocurrency Pump-and-Dump Scheme" (USENIX Security) | Predicting which coin a scheduled Telegram pump will target, mostly from coin features and pump-group history, not price data alone. |
| La Morgia et al. 2020, real-time pump detection (ICCCN) | Detected Telegram pumps on Binance within about 25 seconds of start from trade data. |

(Papers cited from memory; verify titles and findings before quoting them in a video or proposal.)

What this suggests:
- **Detecting a pump in progress works.** Detecting it *before* it starts mostly needs off-exchange signals (pump-group announcements), which this lab excludes.
- **Profit is the open question.** The literature measures detection accuracy, rarely net returns after a realistic entry delay and slippage.
- **OKX lists fewer micro-caps than Binance**, so coordinated pumps may be rarer; new listings, low-float perps and news spikes may dominate instead.

## Recommended Direction

**An offline event study first; build nothing live until it passes.**

1. **Universe:** all OKX USDT spot pairs and USDT perpetuals that traded in the window, including delisted ones (to avoid survivorship bias).
2. **Data:** OKX 1-minute candles (REST history) and, where OKX publishes it, historical trade data. Order-book depth is not available historically for free, so slippage is modelled pessimistically from volume and spread proxies.
3. **Signal:** a binancePump-style rule using only data up to the signal bar: price change and volume change over the last N minutes against the symbol's own trailing distribution. A small grid fixed in advance (for example 3 lookbacks x 3 thresholds).
4. **Trade:** enter at the open of the bar **after** the signal (reaction delay), exit by a fixed horizon (for example 5, 15 or 60 minutes) or a trailing stop. Both long-on-pump and short-on-dump-after-pump variants are predeclared.
5. **Costs:** taker fee per side, plus slippage that grows with order size relative to recent volume, plus a latency penalty (fill at the worse of next-bar open and signal-bar close plus x%).
6. **Baselines:** random entries on the same symbols at the same hours with the same costs (1,000 seeds), and buy-and-hold of the universe.

## Staged Gates (each must pass before the next starts)

| Stage | What | Pass gate | Money at risk |
| --- | --- | --- | --- |
| 0. Data | 1m candles for the full OKX universe incl. delisted, gap-checked, pinned by SHA-256 | Clean, reproducible snapshot; holdout period sealed | 0 |
| 1. Event study | Predeclared signal grid, one development round, net of fees + modelled slippage + latency penalty | Mean net return per event > 0 with a bootstrap 95% lower bound > 0, beats 951 of 1,000 random-entry seeds, enough events (>= 200) | 0 |
| 2. Holdout | Score the single selected cell once on the sealed period | Same gate | 0 |
| 3. Live recording | Record the OKX public websocket (tickers, trades, top-of-book) for 4+ weeks; paper-trade the rule with real book depth | Paper result within the Stage 1 envelope; measured latency and slippage not worse than modelled | 0 |
| 4. Demo / tiny live | Only on explicit approval, same firewall as the OKX Jev lab | Not planned now | TBD |

## Key Assumptions to Validate

- [ ] **Pumps continue after they become detectable.** If most of the move is over by the next bar, the idea dies in Stage 1. This is the make-or-break assumption.
- [ ] **Slippage on thin books is survivable.** The modelled slippage must be checked against real book depth in Stage 3; Stage 1 cannot prove it.
- [ ] **Retail latency is enough.** Colocated bots see pumps first. Measure our round trip to OKX (servers are in Asia) in Stage 3.
- [ ] **OKX historical data covers the universe**, including delisted pairs and 1-minute history far enough back. Confirm what the OKX historical data download offers before writing the spec.
- [ ] **The rule is not just momentum in disguise.** Compare against a plain momentum rule with the same costs.

## MVP Scope

In:
- New repo `okx-pump-detector-lab` (private at first), reusing the OKX Jev lab's conventions: snapshot pinning, offline replay, predeclared spec, reviewer recomputation, sealed holdout.
- Stage 0 and Stage 1 only: 1m data for the universe, signal rules, event study, random-entry baseline.
- A port of binancePump's detection logic to OKX as the first rule family, so the 2019 idea gets its first honest profit test.

Out of the MVP: websocket recording, any keys, any orders, Telegram scraping.

## Not Doing (and Why)

- **Organizing or joining pumps** ; that is market manipulation. The lab only reacts to public market data.
- **Telegram or social signals for pre-pump prediction** ; this is where the literature's "before" signal comes from, but it adds scraping, lookahead risk and legal grey zones. Possible later stage only.
- **High-frequency market making** ; same reason as the previous lab: latency races against colocated firms.
- **Leverage on the entry** ; pump reversals are faster than the pumps.
- **Re-using the OKX Jev lab's holdout** ; it covers BTC/ETH only and is reserved for one pre-registered hypothesis there.

## Open Questions (answered by Oguz 2026-12-15)

- **Universe:** both spot and perpetuals (continuation on spot, fade-short on perps).
- **Windows:** start in 2020 to include the extreme era (DeFi, 2021 meme and NFT mania, LUNA, FTX); split half and half by time. Development [2020-01-01, 2023-06-01), holdout [2023-06-01, 2026-12-01).
- **Liquidity filter:** parametric in the position size N; the market must be at least 10 times our order. Gated run at N = 1,000 USDT, larger N as sensitivity.
- **Video:** yes, this is season 2 of the [OKX lab video series](../videos/okx-jev-trading-lab/series_plan), whatever the result.

## File Locations

Predecessor idea: [okx-jev-futures-trading-lab.md](okx-jev-futures-trading-lab) (closed FAIL 2026-12-15; repo `C:\Users\oguz\source\repos\okx-jev-trading-lab`)
Original detector: https://github.com/ogu83/binancePump
Implementation repo: not created yet.
