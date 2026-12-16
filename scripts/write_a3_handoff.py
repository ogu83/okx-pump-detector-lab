"""Write the P1c handoff from pinned verification output."""

from pathlib import Path

from okx_pump.market_data_archives import read_json


def main():
    result = read_json(Path("data/verification/stage-0-v2/result.json"))
    pinned = read_json(Path("data/reference/swap-instruments-2026-12-16.json"))
    listed = {row["instId"] for row in pinned["data"] if row.get("settleCcy") == "USDT"
              and row.get("ctType") == "linear"}
    by_id = result["pair"]["by_id"]
    unlisted = [value for key, value in by_id.items() if key not in listed]
    no_pair = [(key, value["bars"]) for key, value in by_id.items() if not value["paired"]]
    lines = ["# Agent result 4: P1c snapshot v2", "",
             "Commits: `56b4272` (A3 build and verify), `b7b5a8e` (ordered replay prefetch); final verification and handoff commit follows.",
             "Tests: 41 passed. Raw ZIPs were rehashed against the manifest before each build.",
             "P1b declared one inference rule although A2 permitted up to three; the rule failed and A3 supersedes ctVal inference.",
             f"v2 manifest SHA-256: `{result['manifest_sha256']}`. Offline replay: "
             f"`{result['replay_sha256']}`; {result['files']} files matched byte for byte.",
             "Funding, roster and conflicts were copied from v1 and pinned by their hashes in the v2 manifest.", "",
             "## Counts", "",
             f"Null spot quote volume: {result['nulls']['spot_candles']:,}. "
             f"Null swap contracts: {result['nulls']['swap_candles']:,}.",
             f"Swap minutes with zero spot candidates: {result['pair']['counts']['zero']:,}; "
             f"several candidates: {result['pair']['counts']['several']:,}.",
             f"For 82 unlisted IDs: zero {sum(x['zero'] for x in unlisted):,}; "
             f"several {sum(x['several'] for x in unlisted):,}.",
             f"No spot pair at any minute: {len(no_pair)} IDs, "
             f"{sum(bars for _, bars in no_pair):,} bars. P1b found 22 IDs and 8,415,017 bars "
             "using only plain spot IDs. V2 also matches `#OLD#` spot IDs by base and uses actual "
             "minute overlap; that accounts for the smaller count.", "",
             ", ".join(f"{inst} ({bars:,})" for inst, bars in no_pair) + ".", "",
             "Development spot quote volume by UTC year:", ""]
    lines += [f"- {year}: {amount:.6g} USDT" for year, amount in sorted(result["spot_quote_by_year"].items())]
    lines += ["", "## REST volume checks", "",
              "Seed 20261216. One bounded 100-minute window per listed instrument-day. "
              "Errors are `|A2 quote / REST volCcyQuote - 1|` over shared nonzero minutes. "
              "There is no pass threshold.", "",
              "| Product | Instrument | Day | OHLC float equal / shared | Volume result |",
              "| --- | --- | --- | ---: | ---: |"]
    for row in result["rest"]:
        if row["product"] == "spot_candles":
            value = f"n={row['nonzero']}, median={row['median']}, p99={row['p99']}"
        else:
            value = f"contracts={row['contracts_equal']}/{row['shared']}"
        lines.append(f"| {row['product']} | {row['inst_id']} | {row['label']} | "
                     f"{row['ohlc_float_equal']}/{row['shared']} | {value} |")
    lines += ["", "Not verified: holdout prices, returns, signals, historical point-in-time "
              "spot instrument listings, or REST values beyond the sampled windows. "
              "The pairing table uses bar presence and may split a continuous interval at a month boundary.", ""]
    handoff = Path("docs/coding_task/agent_result_4.md")
    handoff.write_text("\n".join(lines), encoding="utf-8")
    if handoff.stat().st_size >= 6000:
        raise ValueError("handoff exceeds 6 KB")


if __name__ == "__main__":
    main()
