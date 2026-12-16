"""A3 candle projection and minute-presence spot pairing."""

from collections import defaultdict

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

from .guard import assert_before_holdout
from .market_data_build import (CANDLE_FIELDS, CONFLICT_SCHEMA, MINUTE_MS, CandleDay,
                                eligible_rows, numeric_column, remove_duplicates)

SPOT_SCHEMA = pa.schema([("inst_id", pa.string()), ("open_time", pa.int64())] +
                        [(name, pa.float64()) for name in ("open", "high", "low", "close", "base_volume", "quote_volume")])
SWAP_SCHEMA = pa.schema([("inst_id", pa.string()), ("open_time", pa.int64())] +
                        [(name, pa.float64()) for name in ("open", "high", "low", "close", "contracts")])
PAIR_SCHEMA = pa.schema([("swap_id", pa.string()), ("start", pa.int64()),
                         ("end", pa.int64()), ("spot_id", pa.string())])


def base_id(inst):
    return inst.split("-USDT")[0]


def clean_v2(source: pa.Table, kind: str, label):
    if set(source.column_names) != set(CANDLE_FIELDS):
        raise ValueError("unexpected candle schema")
    eligible = eligible_rows(source, kind, label, "open_time")
    stamps = eligible["_stamp"].to_numpy()
    if np.any(stamps % MINUTE_MS):
        raise ValueError("off-grid candle timestamp")
    rows, conflicts, exact, variants = remove_duplicates(eligible)
    if len(rows):
        assert_before_holdout(int(pc.max(rows["_stamp"]).as_py()))
    ohlc = [numeric_column(rows[name], name) for name in ("open", "high", "low", "close")]
    volume = numeric_column(rows["vol"], "vol")
    if volume.null_count:
        raise ValueError("null volume")
    if kind == "SPOT":
        typical = pc.divide(pc.add(pc.add(ohlc[1], ohlc[2]), ohlc[3]), 3.0)
        arrays = [rows["instrument_name"], rows["_stamp"], *ohlc, volume, pc.multiply(volume, typical)]
        schema = SPOT_SCHEMA
    else:
        arrays = [rows["instrument_name"], rows["_stamp"], *ohlc, volume]
        schema = SWAP_SCHEMA
    bars = pa.Table.from_arrays(arrays, schema=schema).sort_by([("inst_id", "ascending"),
                                                                 ("open_time", "ascending")])
    conflict_table = pa.Table.from_arrays([conflicts["instrument_name"], conflicts["_stamp"]],
                                           schema=CONFLICT_SCHEMA).sort_by([
                                               ("inst_id", "ascending"), ("open_time", "ascending")])
    return CandleDay(bars, conflict_table, pc.unique(eligible["instrument_name"]).to_pylist(),
                     exact, variants, 0)


def pair_intervals(swaps, spots):
    """Return [start,end) intervals and missing/ambiguous swap-minute counts."""
    by_base = defaultdict(list)
    for inst, times in spots.items():
        by_base[base_id(inst)].append((inst, set(times)))
    result = []
    counts = {"zero": 0, "several": 0}
    for swap_id, times in sorted(swaps.items()):
        current = None
        for stamp in sorted(times):
            candidates = [inst for inst, present in by_base[base_id(swap_id)] if stamp in present]
            if len(candidates) != 1:
                counts["zero" if not candidates else "several"] += 1
            spot_id = candidates[0] if len(candidates) == 1 else None
            if current and (spot_id != current[3] or stamp != current[2]):
                result.append(tuple(current))
                current = None
            if spot_id is not None:
                if current is None:
                    current = [swap_id, stamp, stamp + MINUTE_MS, spot_id]
                else:
                    current[2] = stamp + MINUTE_MS
        if current:
            result.append(tuple(current))
    return result, counts


def pair_month(swaps, spots):
    """Vectorized pairing for a monthly partition."""
    by_base = defaultdict(list)
    for inst, times in spots.items():
        by_base[base_id(inst)].append((inst, times))
    intervals = []
    counts = {"zero": 0, "several": 0}
    id_counts = {}
    for swap_id, times in swaps.items():
        times = np.sort(times)
        candidates = by_base[base_id(swap_id)]
        match_count = np.zeros(len(times), dtype=np.uint8)
        chosen = np.full(len(times), -1, dtype=np.int16)
        for index, (_, spot_times) in enumerate(candidates):
            hits = np.isin(times, spot_times, assume_unique=True)
            chosen[hits] = index
            match_count[hits] += 1
        zero = int(np.count_nonzero(match_count == 0))
        several = int(np.count_nonzero(match_count > 1))
        counts["zero"] += zero
        counts["several"] += several
        id_counts[swap_id] = {"bars": len(times), "zero": zero, "several": several,
                              "paired": int(np.count_nonzero(match_count == 1))}
        chosen[match_count != 1] = -1
        if not len(times):
            continue
        breaks = np.flatnonzero((np.diff(chosen) != 0) | (np.diff(times) != MINUTE_MS)) + 1
        for group in np.split(np.arange(len(times)), breaks):
            index = int(chosen[group[0]])
            if index >= 0:
                intervals.append((swap_id, int(times[group[0]]), int(times[group[-1]] + MINUTE_MS),
                                  candidates[index][0]))
    return intervals, counts, id_counts


def grouped_times(table):
    """Split a two-column Arrow table by instrument without Python row objects."""
    names = table["inst_id"].combine_chunks().dictionary_encode()
    codes = names.indices.to_numpy()
    stamps = table["open_time"].to_numpy()
    order = np.argsort(codes, kind="stable")
    sorted_codes = codes[order]
    boundaries = np.flatnonzero(np.diff(sorted_codes)) + 1
    groups = np.split(order, boundaries)
    labels = names.dictionary.to_pylist()
    return {labels[int(codes[group[0]])]: stamps[group] for group in groups if len(group)}
