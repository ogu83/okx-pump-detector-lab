import json
import sys


def test_stage1_renderer_on_synthetic_report(tmp_path, monkeypatch):
    sys.path.insert(0, "scripts")
    import report_stage1
    root, replay = tmp_path/"primary", tmp_path/"replay"
    root.mkdir()
    replay.mkdir()
    cell = {"direction": "fade", "L": 5, "theta": .05, "H": 15, "n": 200,
            "mean": .01, "median": .01, "total": 2., "hit_rate": .6, "lower": .001,
            "beats": 951, "top_base": "X", "concentration": .2,
            "half_means": [.01, .02], "max_concurrency": 2, "dropped": {"funding_gap": 1},
            "baseline_seed_scores": [{"seed": 1, "mean": .001, "dropped": 0}],
            "yearly": {"2023": {"events": 200, "mean": .01}},
            "top5_bases": [{"base": "X", "events": 20, "net": .4}]}
    report = {"verdict": "Stage 1 PASS", "selected": {"direction": "fade", "L": 5,
              "theta": .05, "H": 15}, "gates_failed": [], "cells": [cell],
              "engine_commit": "abc", "snapshot_manifest_sha256": "def"}
    for path in (root, replay):
        (path/"report.json").write_text(json.dumps(report))
        (path/"report.md").write_text("same\n")
    (root/"run-metadata.json").write_text(json.dumps({"wall_start_utc": "2026-12-16T00:00:00+00:00",
        "wall_end_utc": "2026-12-16T00:01:00+00:00", "stages_seconds": {"load": 1}}))
    for filename in ("report-info-n10000-s0.25.json", "report-info-n100000-s0.25.json",
                     "report-info-n1000-s0.1.json", "report-info-n1000-s0.5.json"):
        (root/filename).write_text(json.dumps({"cells": [cell]}))
    monkeypatch.setattr(report_stage1, "ROOT", root)
    monkeypatch.setattr(report_stage1, "REPLAY", replay)
    monkeypatch.setattr(report_stage1, "DEST", tmp_path/"stage-1.md")
    report_stage1.main()
    output = (tmp_path/"stage-1.md").read_text()
    assert output.startswith("# Stage 1 PASS")
    assert "2023 | 200" in output
    assert "informational, not used for selection or gates" in output
