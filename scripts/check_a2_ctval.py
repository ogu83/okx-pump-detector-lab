"""Bounded 10-day REST check of pinned swap contract sizes."""

import json
import time
from datetime import date
from pathlib import Path
from random import Random

import requests

from okx_pump.market_data_archives import file_window, read_json, write_json
from okx_pump.guard import assert_before_holdout


def main():
    evidence = Path("data/verification/stage-0-v2")
    inference = read_json(evidence / "inference.json")
    published = {item["instId"]: float(item["ctVal"]) for item in read_json(Path(inference["reference"]))["data"]
                 if item.get("settleCcy") == "USDT" and item.get("ctType") == "linear"}
    records = [row for row in inference["records"] if row["listed"]]
    Random(20261216).shuffle(records)
    prior = evidence / "ctval-rest.json"
    samples = read_json(prior)["samples"] if prior.exists() else []
    session = requests.Session()
    session.headers.update({"User-Agent": "ResearchDataClient/1.0"})
    selected = records[:10]
    pending = [row for row in selected if row["inst_id"] not in {sample["inst_id"] for sample in samples}
               or next(sample for sample in samples if sample["inst_id"] == row["inst_id"])["nonzero"] == 0]
    for row in pending:
        start, _ = file_window(date.fromisoformat(row["label"]))
        after = start + (1300 if any(s["inst_id"] == row["inst_id"] for s in samples) else 100) * 60_000
        assert_before_holdout(after)
        response = session.get("https://www.okx.com/api/v5/market/history-candles",
                               params={"instId": row["inst_id"], "bar": "1m", "after": str(after),
                                       "before": str(start - 1), "limit": "100"}, timeout=30)
        response.raise_for_status()
        payload = response.json()
        if payload.get("code") != "0":
            raise ValueError(payload.get("msg"))
        rows = payload["data"]
        if any(not start <= int(bar[0]) < after for bar in rows):
            raise ValueError("REST bar outside development sample")
        ratios = [float(bar[6]) / float(bar[5]) for bar in rows if float(bar[5]) > 0]
        target = published[row["inst_id"]]
        sample = {"inst_id": row["inst_id"], "label": row["label"], "ctval": target,
                  "nonzero": len(ratios), "matches": sum(abs(value - target) <= 1e-10 * target for value in ratios)}
        samples = [s for s in samples if s["inst_id"] != row["inst_id"]]
        samples.append(sample)
        print(json.dumps(sample), flush=True)
        time.sleep(0.35)
    write_json(evidence / "ctval-rest.json", {"seed": 20261216, "samples": samples})


if __name__ == "__main__":
    main()
