"""Stage 1d rollover entry and the --stage 1d evaluator, on hand-computed fixtures."""

from datetime import UTC, datetime

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from okx_pump.bars import BarSeries, fill_gaps
from okx_pump.trades import execute_rollover, rollover_trigger


def bar_series(closes, highs=None, lows=None, broken=None, start=None):
    n = len(closes)
    stamp = int(datetime(2023, 5, 1, tzinfo=UTC).timestamp() * 1000) if start is None else start
    times = stamp + np.arange(n, dtype=np.int64) * 60_000
    highs = np.asarray(highs) if highs is not None else np.asarray(closes, dtype=float)
    lows = np.asarray(lows) if lows is not None else np.asarray(closes, dtype=float)
    broken = np.zeros(n, dtype=bool) if broken is None else np.asarray(broken)
    return BarSeries("X-USDT-SWAP", times, np.asarray(closes, dtype=float), highs.astype(float),
                     lows.astype(float), np.asarray(closes, dtype=float),
                     np.ones(n), broken)


def test_trigger_uses_trigger_bar_own_high():
    # Signal at index 2 (high 100, close 100). The trigger bar's own high (110) is folded
    # into P before its close is compared: 106 <= 110 * 0.97 (106.7) triggers, even though
    # 106 is above the earlier peak's threshold of 100 * 0.97 = 97.
    closes = [100, 100, 100, 106]
    highs = [100, 100, 100, 110]
    s = bar_series(closes, highs=highs)
    assert rollover_trigger(s, 2) == ("trigger", 3)


def test_trigger_on_exact_threshold():
    # Peak = 100; threshold 97. Close exactly 97 triggers (at or below).
    s = bar_series([100, 100, 97])
    assert rollover_trigger(s, 0) == ("trigger", 2)


def test_first_trigger_wins():
    s = bar_series([100, 100, 97, 96])
    assert rollover_trigger(s, 0) == ("trigger", 2)


def test_no_trigger_within_sixty_minutes():
    closes = [100] * 62
    s = bar_series(closes)
    assert rollover_trigger(s, 0) == ("no_trigger", None)


def test_trigger_at_minute_sixty_but_not_sixty_one():
    # 61 bars after t: bars 1..61 are within (t, t+60]. Minute 60 (k=60) is the last in-window
    # bar; minute 61 (k=61) is out of window.
    closes = [100] * 63
    closes[60] = 90
    closes[61] = 80
    s = bar_series(closes)
    assert rollover_trigger(s, 0) == ("trigger", 60)
    closes2 = [100] * 63
    closes2[61] = 80
    s2 = bar_series(closes2)
    assert rollover_trigger(s2, 0) == ("no_trigger", None)


def test_broken_gap_before_trigger_is_rollover_gap():
    s = bar_series([100, 100, 90])
    s.broken[1] = True
    assert rollover_trigger(s, 0) == ("gap", None)


def test_rollover_missing_k_plus_one_drops():
    # Trigger bar is the last bar, so bar k+1 does not exist.
    s = bar_series([100, 97])
    event, reason = execute_rollover(s, 0, H=15, direction="short", venue="swap",
                                     end=int(datetime(2023, 5, 2, tzinfo=UTC).timestamp() * 1000))
    assert event is None and reason == "missing_entry"


def test_rolling_peak_tracks_all_bars_to_trigger():
    # Peak keeps rising over t..k-1; entry close compares against the maximum high seen so far.
    s = bar_series([100, 101, 102, 103, 90], highs=[100, 101, 102, 103, 90])
    assert rollover_trigger(s, 0) == ("trigger", 4)


def test_rollover_short_net_and_signal_roundtrip():
    # Signal bar t with close 100; peak over bars t..k. Trigger k at close 97 (<=100*0.97).
    # Entry at close of k+1 = 97, exit at close of k+1+H = bar closed 15 minutes later.
    start = int(datetime(2023, 5, 1, tzinfo=UTC).timestamp() * 1000)
    n = 40
    close = np.full(n, 100.)
    close[2] = 97  # trigger bar
    close[3:] = 95.  # entry 97 -> exit 95 is a winning short fill
    s = bar_series([100, 100, 97] + [95] * (n - 3), start=start)
    event, reason = execute_rollover(s, 0, H=15, direction="short", venue="swap",
                                     funding_times=np.array([], dtype=np.int64),
                                     funding_rates=np.array([]),
                                     end=start + (n + 10) * 60_000)
    assert reason is None
    # Entry close time = bar 3 close; exit close time = bar 3+15 = bar 18 close.
    assert event["entry_time"] == start + 3 * 60_000 + 60_000
    assert event["exit_time"] == start + 18 * 60_000 + 60_000


def test_rollover_exit_crossing_development_end_drops():
    # Trigger at bar 1; entry at bar 2; exit at bar 2+15 = 17, whose close would reach or
    # pass the development end, so the trade is dropped with reason window_end.
    start = int(datetime(2023, 5, 1, tzinfo=UTC).timestamp() * 1000)
    n = 20
    s = bar_series([100, 97] + [95] * (n - 2), start=start)
    end = start + 17 * 60_000  # exit close at bar 17 reaches the end exactly
    event, reason = execute_rollover(s, 0, H=15, direction="short", venue="swap",
                                     funding_times=np.array([], dtype=np.int64),
                                     funding_rates=np.array([]), end=end)
    assert event is None and reason == "window_end"


def test_rollover_funding_credited_for_own_entry_and_exit():
    # Short receives +rate for settlements in (entry close, exit close]. A record dated at the
    # trigger bar's own entries/exits must be credited exactly as the immediate path does:
    # a settlement inside (entry_close, exit_close] is credited; one at entry_close is not.
    from okx_pump.trades import FUNDING_INTERVAL, funding_credit
    start = int(datetime(2023, 5, 1, tzinfo=UTC).timestamp() * 1000)
    slot = start - start % FUNDING_INTERVAL
    settlement = slot + FUNDING_INTERVAL  # the slot after the first 08:00 boundary
    records = np.array([settlement], dtype=np.int64)
    rates = np.array([.002])
    # (entry, exit] = (slot+1h, slot+3h] contains the settlement at slot+8h? No: use hours
    # relative to the same slot so the settlement lies strictly inside (entry, exit].
    one_hour = 60 * 60_000
    assert funding_credit(slot + 1 * one_hour, slot + 9 * one_hour, records, rates, "short") == pytest.approx(.002)
    # A settlement at exactly the entry close is excluded.
    assert funding_credit(settlement, settlement + 2 * one_hour, records, rates, "short") == 0.0


# --- End-to-end --stage 1d fixture with a known answer -----------------------

N_INSTRUMENTS = 5
SIGNALS_PER = 40
SIGNAL_SPACING = 121          # minutes between signals (> 120-minute cooldown)
FIRST_SIGNAL = 10_085         # after the 10,080-minute history, plus buffer
N_MINUTES = FIRST_SIGNAL + SIGNALS_PER * SIGNAL_SPACING + 200

START = int(datetime(2023, 5, 1, tzinfo=UTC).timestamp() * 1000)


def write_1d_tree(root):
    root.mkdir(parents=True, exist_ok=True)
    stamps = START + np.arange(N_MINUTES, dtype=np.int64) * 60_000
    price = np.full(N_MINUTES, 100.0)
    contracts = np.full(N_MINUTES, 1.0)
    for j in range(SIGNALS_PER):
        s = FIRST_SIGNAL + j * SIGNAL_SPACING
        price[s:s + 61] = 130.0     # hold the plateau for the whole 60-minute rollover window
        contracts[s] = 100_000.0    # 5x surge relative to a 15-minute median of 1
    for kind, inst_suffix, field in (("spot_candles", "-USDT", "quote_volume"),
                                     ("swap_candles", "-USDT-SWAP", "contracts")):
        target = root / kind / "month=2023-05"
        target.mkdir(parents=True, exist_ok=True)
        rows = []
        for i in range(N_INSTRUMENTS):
            inst = f"S{i:02}-USDT" if kind == "spot_candles" else f"S{i:02}-USDT-SWAP"
            vol = np.full(N_MINUTES, 20_000.0) if kind == "spot_candles" else contracts
            rows.append(pa.table({"inst_id": [inst] * N_MINUTES, "open_time": stamps,
                                  "open": price, "high": price, "low": price, "close": price,
                                  field: vol}))
        pq.write_table(pa.concat_tables(rows), target / "part.parquet")
    pairs = [{"swap_id": f"S{i:02}-USDT-SWAP", "start": int(stamps[0]),
              "end": int(stamps[-1] + 60_000), "spot_id": f"S{i:02}-USDT"}
             for i in range(N_INSTRUMENTS)]
    pq.write_table(pa.Table.from_pylist(pairs), root / "spot_pair.parquet")
    slots = np.arange(START, int(stamps[-1]) + 60_000, 8 * 3_600_000, dtype=np.int64)
    funding = [{"inst_id": f"S{i:02}-USDT-SWAP", "funding_time": int(slot), "funding_rate": 0.0}
               for i in range(N_INSTRUMENTS) for slot in slots]
    pq.write_table(pa.Table.from_pylist(funding), root / "funding.parquet")


def test_1d_end_to_end_known_answer(tmp_path):
    from okx_pump.evaluate_1d import evaluate_1d
    write_1d_tree(tmp_path)
    report = evaluate_1d(tmp_path)
    cells = report["cells"]
    assert len(cells) == 4
    by_entry = {cell["entry"]: cell for cell in cells}
    assert set(by_entry) == {"immediate", "rollover"}
    for cell in cells:
        assert cell["direction"] == "fade" and cell["L"] == 15 and cell["H"] == 15
        assert cell["theta"] in (0.1, 0.2)
    total_signals = N_INSTRUMENTS * SIGNALS_PER
    for mode, cell in by_entry.items():
        if mode == "immediate":
            # Every signal produces a trade; the flat 130 plateau gives a known losing short.
            assert cell["n"] == total_signals
            assert cell["dropped"].get("no_trigger", 0) == 0
            assert cell["mean"] == pytest.approx(1 - 1.001 / 0.999 - 0.001, abs=1e-9)
        else:
            # The plateau never falls 3% from the peak, so every signal is no_trigger.
            assert cell["n"] == 0
            assert cell["dropped"].get("no_trigger", 0) == total_signals
            assert cell["dropped"].get("rollover_gap", 0) == 0
    # Selection: both immediate cells have n >= 200 and identical scores, so theta 0.10 wins.
    assert report["selected"] == {"theta": 0.1, "L": 15, "H": 15, "direction": "fade",
                                  "entry": "immediate"}
    assert report["verdict"] == "Stage 1d FAIL"
    assert set(report["gates_failed"]) == {"G2", "G3", "G4", "G5", "G6"}


def test_1d_report_bytes_replay_identical(tmp_path):
    from okx_pump.evaluate_1d import run_1d
    write_1d_tree(tmp_path)
    out = tmp_path / "out"
    run_1d(tmp_path, out)
    first = (out / "report.json").read_bytes(), (out / "report.md").read_bytes()
    assert (out / "hashes.json").exists()
    assert (out / "run-metadata.json").exists()
    run_1d(tmp_path, out)
    assert first == ((out / "report.json").read_bytes(), (out / "report.md").read_bytes())

