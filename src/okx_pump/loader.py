"""Read a v2 Parquet tree while independently refusing holdout bars."""

from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from .bars import BarSeries, assert_development, fill_gaps


def load_snapshot(path: Path, months=None):
    products = {}
    for name, volume_field in (("spot_candles", "quote_volume"), ("swap_candles", "contracts")):
        grouped = {}
        for file in sorted((path/name).rglob("*.parquet")):
            if months is not None and file.parent.name.removeprefix("month=") not in months:
                continue
            table = pq.read_table(file, columns=["inst_id", "open_time", "open", "high", "low", "close", volume_field])
            assert_development(table["open_time"].to_numpy())
            # Partition by id using Arrow dictionary codes, avoiding Python row objects.
            names = table["inst_id"].combine_chunks().dictionary_encode()
            codes = names.indices.to_numpy()
            labels = names.dictionary.to_pylist()
            order = np.argsort(codes, kind="stable")
            split = np.flatnonzero(np.diff(codes[order]))+1 if len(order) else []
            columns = [table[col].to_numpy() for col in ("open_time", "open", "high", "low", "close", volume_field)]
            for indices in np.split(order, split):
                if len(indices):
                    inst = labels[int(codes[indices[0]])]
                    grouped.setdefault(inst, []).append([col[indices] for col in columns])
        product = {}
        for inst, chunks in grouped.items():
            fields = [np.concatenate([chunk[j] for chunk in chunks]) for j in range(6)]
            sort = np.argsort(fields[0], kind="stable")
            fields = [field[sort] for field in fields]
            product[inst] = fill_gaps(BarSeries(inst, fields[0].astype(np.int64), *fields[1:],
                                                np.zeros(len(fields[0]), dtype=bool)))
        products[name] = product
    pair_path = path/"spot_pair.parquet"
    pairs = pq.read_table(pair_path).to_pylist() if pair_path.exists() else []
    funding_path = path/"funding.parquet"
    funding = pq.read_table(funding_path).to_pylist() if funding_path.exists() else []
    return products, pairs, funding
