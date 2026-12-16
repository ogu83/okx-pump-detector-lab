"""Evaluate the frozen A2 rule from pinned archives and one public instruments call."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.parquet as pq
import requests

from okx_pump.market_data_archives import PRODUCTS, read_json, sha256, write_json
from okx_pump.market_data_build import read_bundle, remove_duplicates, eligible_rows
from okx_pump.market_data_verify import verify_raw
from okx_pump.market_data_build import raw_inventory
from okx_pump.volume_inference import RULES


def base_id(inst):
    return inst.split("-USDT")[0]


def load_series(raw, inventory, product, label, inst):
    item = inventory[product]["files"].get(label.isoformat())
    if item is None:
        return {}
    table = read_bundle(raw / product / item["filename"])
    table = table.filter(pc.equal(table["instrument_name"], inst))
    if not len(table):
        return {}
    table, _, _, _ = remove_duplicates(eligible_rows(table, PRODUCTS[product].kind, label, "open_time"))
    return {row["_stamp"]: float(row["vol"]) for row in table.select(["_stamp", "vol"]).to_pylist()}


def main():
    raw = Path("data/raw")
    inventory = raw_inventory(raw)
    stamp = datetime.now(UTC).date().isoformat()
    reference = Path("data/reference") / f"swap-instruments-{stamp}.json"
    reference.parent.mkdir(parents=True, exist_ok=True)
    if reference.exists():
        payload = read_json(reference)
    else:
        print(f"Verified {verify_raw(raw, inventory)} raw ZIPs", flush=True)
        response = requests.get("https://www.okx.com/api/v5/public/instruments",
                                params={"instType": "SWAP"}, headers={"User-Agent": "ResearchDataClient/1.0"},
                                timeout=30)
        response.raise_for_status()
        payload = response.json()
        if payload.get("code") != "0":
            raise ValueError("instruments response failed")
        reference.write_bytes(response.content)
    print(f"Pinned {reference} {sha256(reference)}", flush=True)
    published = {item["instId"]: float(item["ctVal"]) for item in payload["data"]
                 if item.get("instType") == "SWAP" and item.get("settleCcy") == "USDT"
                 and item.get("ctType") == "linear" and item.get("ctValCcy")}
    roster = pq.read_table("data/snapshots/stage-0-dev/roster.parquet").to_pylist()
    spots = {row["inst_id"]: row for row in roster if row["product"] == "spot_candles"}
    swaps = {row["inst_id"]: row for row in roster if row["product"] == "swap_candles"}
    ctvals = sorted(set(published.values()))
    results = {name: {"evaluated": 0, "hits": 0, "misses": []} for name, _ in RULES}
    excluded = []
    records = []
    for inst, swap in sorted(swaps.items()):
        spot_id = base_id(inst) + "-USDT"
        spot = spots.get(spot_id)
        if spot is None:
            excluded.append({"inst_id": inst, "bars": swap["bar_count"], "reason": "no same-base spot"})
            continue
        first = max(spot["first_open_time"], swap["first_open_time"])
        last = min(spot["last_open_time"], swap["last_open_time"])
        if first > last:
            excluded.append({"inst_id": inst, "bars": swap["bar_count"], "reason": "no overlapping days"})
            continue
        first_day = (datetime.fromtimestamp(first / 1000, UTC) + timedelta(hours=8)).date()
        last_day = (datetime.fromtimestamp(last / 1000, UTC) + timedelta(hours=8)).date()
        series = None
        duration = (last_day - first_day).days
        offsets = sorted(set([*range(min(7, duration + 1)), duration // 2, duration]))
        for offset in offsets:
            label = first_day + timedelta(days=offset)
            spot_vol = load_series(raw, inventory, "spot_candles", label, spot_id)
            swap_vol = load_series(raw, inventory, "swap_candles", label, inst)
            common = sorted(spot_vol.keys() & swap_vol.keys())
            if any(spot_vol[t] > 0 and swap_vol[t] > 0 for t in common):
                series = ([spot_vol[t] for t in common], [swap_vol[t] for t in common])
                break
        if series is None:
            excluded.append({"inst_id": inst, "bars": swap["bar_count"], "reason": "no positive overlapping minutes"})
            continue
        if inst in published:
            for name, rule in RULES:
                inferred = rule(*series, ctvals)
                result = results[name]
                result["evaluated"] += 1
                if inferred == published[inst]:
                    result["hits"] += 1
                else:
                    result["misses"].append({"inst_id": inst, "true_ctval": published[inst],
                                             "inferred_ctval": inferred})
        records.append({"inst_id": inst, "spot_id": spot_id, "label": label.isoformat(),
                        "bars": swap["bar_count"], "listed": inst in published})
        print(f"Evaluated {inst} {label}", flush=True)
    output = Path("data/verification/stage-0-v2")
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "inference.json", {"reference": str(reference), "reference_sha256": sha256(reference),
                                         "rules": results, "excluded": excluded, "records": records,
                                         "swap_bars": sum(row["bar_count"] for row in swaps.values())})
    print(json.dumps(results, indent=2), flush=True)


if __name__ == "__main__":
    main()
