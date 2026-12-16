"""Write the deterministic A2 stop handoff from local evaluation evidence."""

from pathlib import Path

from okx_pump.market_data_archives import read_json


def main():
    data = read_json(Path("data/verification/stage-0-v2/inference.json"))
    checks = read_json(Path("data/verification/stage-0-v2/ctval-rest.json"))["samples"]
    rule = data["rules"]["turnover_ratio"]
    unlisted = [row for row in data["records"] if not row["listed"]]
    excluded = data["excluded"]
    unlisted_bars = sum(row["bars"] for row in unlisted + excluded)
    no_spot = [row for row in excluded if row["reason"] == "no same-base spot"]
    lines = [
        "# Agent result 3: A2 inference gate STOP", "",
        "Commits: `604e9bf` froze rule and tests before evaluation; final documentation/code commit follows this handoff.",
        "Tests: 35 passed. All 2,414 raw ZIP hashes matched the raw manifest before the one instruments request.",
        f"Pinned public SWAP instruments: `{data['reference']}`, SHA-256 `{data['reference_sha256']}`.",
        "The response contains the published `ctVal`, `ctValCcy`, `ctType`, and `settleCcy` fields; "
        "evaluation used USDT-settled linear swaps with a nonempty `ctValCcy`.", "",
        "## Contract-size REST cross-check", "",
        "Seed 20261216; one development archive day per instrument. For each nonzero REST minute, "
        "compared `volCcy / vol` with pinned ctVal using relative float tolerance 1e-10.", "",
        "| Instrument | Day | ctVal | Matches / nonzero minutes |", "| --- | --- | ---: | ---: |",
    ]
    for row in checks:
        lines.append(f"| {row['inst_id']} | {row['label']} | {row['ctval']:g} | {row['matches']} / {row['nonzero']} |")
    lines += ["", "## Predeclared inference rule", "",
              "`turnover_ratio`: median of same-minute positive spot base volume / swap contracts on "
              "the first observed overlapping development day, snapped to the nearest published ctVal "
              "(smaller value breaks ties).", "",
              "| Rule | Evaluated listed swaps | Exact hits | Misses |", "| --- | ---: | ---: | ---: |",
              f"| turnover_ratio | {rule['evaluated']} | {rule['hits']} | {len(rule['misses'])} |", "",
              "Every miss (published -> inferred):", ""]
    lines += [f"- {row['inst_id']}: {row['true_ctval']:g} -> {row['inferred_ctval']:g}"
              for row in rule["misses"]]
    lines += ["", "No rule qualifies under A2's zero-miss criterion. No ctVal was assigned to an unlisted ID. "
              "The task stops after step 3; no v2 snapshot, replay, manifest, REST quote-volume error, or yearly totals exist.", "",
              "## Exclusions at this gate", "",
              f"Unlisted swap IDs account for {unlisted_bars:,} / {data['swap_bars']:,} bars "
              f"({unlisted_bars / data['swap_bars']:.2%}). They are all excluded from any prospective v2 "
              "until Oguz decides how to handle the failed inference gate.", "",
              f"No same-base spot pair: {len(no_spot)} IDs, {sum(x['bars'] for x in no_spot):,} bars:", "",
              ", ".join(row["inst_id"] for row in no_spot) + ".", "",
              "All other unlisted IDs (including those with no positive sampled overlap):", "",
              ", ".join(sorted({row["inst_id"] for row in unlisted + excluded if row not in no_spot})) + ".", "",
              "Not verified: historical ctVal for delisted or `#OLD#` IDs; the seven-day/boundary "
              "overlap search may miss a later overlap for some unlisted IDs. This cannot affect the "
              "84-listed-swap failure finding. No returns, signals, or price-change statistics were computed.", ""]
    Path("docs/coding_task/agent_result_3.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
