from datetime import date
from zipfile import ZipFile

import pyarrow as pa

from okx_pump import market_data_build
from okx_pump.market_data_archives import PRODUCTS, file_name, file_window, sha256, write_json
from okx_pump.market_data_build import (
    CANDLE_FIELDS, bundle_in_universe, clean_candles, read_bundle, snapshot_manifest, volume_columns,
)


def test_bundle_symbol_preserves_old_incarnations_and_filters():
    assert bundle_in_universe("NAN-USDT", "SPOT")
    assert bundle_in_universe("NAS-USDT#OLD#1681374092968", "SPOT")
    assert bundle_in_universe("BTC-USDT-SWAP#OLD#1681374092968", "SWAP")
    assert not bundle_in_universe("BTC-USD-SWAP", "SWAP")
    assert not bundle_in_universe("BTC-USDT-230630", "SWAP")
    assert not bundle_in_universe("USDE-USDT", "SPOT")
    assert not bundle_in_universe("BTC3L-USDT", "SPOT")


def test_bundle_reader_preserves_literal_names_and_empty_strings(tmp_path):
    path = tmp_path / "example.zip"
    with ZipFile(path, "w") as bundle:
        bundle.writestr("example.csv",
                        "instrument_name,confirm\nNAN-USDT,\nNAS-USDT#OLD#1681374092968,1\n")
    assert read_bundle(path).to_pylist() == [
        {"instrument_name": "NAN-USDT", "confirm": ""},
        {"instrument_name": "NAS-USDT#OLD#1681374092968", "confirm": "1"},
    ]


def test_conflicting_minute_loses_all_variants_including_identical_copies():
    label = date(2021, 9, 1)
    start, _ = file_window(label)
    first = ["NAN-USDT", "1", "2", "1", "1", "5", "7", "6", str(start), "1"]
    conflict = first.copy()
    conflict[9] = "0"  # Even a difference in an unprojected field is a conflict.
    next_bar = first.copy()
    next_bar[8] = str(start + 60_000)
    rows = [first, first, conflict, next_bar]
    table = pa.table(dict(zip(CANDLE_FIELDS, zip(*rows))))
    frame = clean_candles(table, "SPOT", label)
    assert frame.exact_duplicates == 1
    assert frame.conflicting_variants == 2
    assert frame.conflicts.to_pylist() == [{"inst_id": "NAN-USDT", "open_time": start}]
    assert frame.bars["open_time"].to_pylist() == [start + 60_000]
    assert frame.bars["base_volume"].to_pylist() == [5.0]
    assert frame.bars["quote_volume"].to_pylist() == [6.0]


def test_volume_mapping_uses_contract_ccy_for_swap_base_only():
    assert volume_columns("SPOT") == ("vol", "vol_quote")
    assert volume_columns("SWAP") == ("vol_ccy", "vol_quote")


def test_legacy_spot_quote_volume_comes_from_vol_ccy_when_quote_is_unset():
    label = date(2020, 1, 2)
    start, _ = file_window(label)
    source = pa.table(dict(zip(CANDLE_FIELDS, [
        ["LTC-USDT"], ["1"], ["2"], ["1"], ["1"], ["5"], ["6"], ["None"], [str(start)], ["1"],
    ])))
    day = clean_candles(source, "SPOT", label)
    assert day.bars["quote_volume"].to_pylist() == [6.0]
    assert day.legacy_spot_quote_rows == 1


def test_legacy_swap_missing_currency_volumes_are_not_contract_volume():
    label = date(2021, 9, 1)
    start, _ = file_window(label)
    source = pa.table(dict(zip(CANDLE_FIELDS, [
        ["BTC-USDT-SWAP"], ["1"], ["2"], ["1"], ["1"], ["5"], ["None"], ["None"], [str(start)], ["1"],
    ])))
    day = clean_candles(source, "SWAP", label)
    assert day.bars["base_volume"].to_pylist() == [None]
    assert day.bars["quote_volume"].to_pylist() == [None]


def test_manifest_pins_raw_manifest_and_output_bytes(tmp_path):
    raw = tmp_path / "raw.json"
    raw.write_bytes(b"{}\n")
    out = tmp_path / "snapshot"
    out.mkdir()
    (out / "coverage.json").write_bytes(b"{\"ok\":true}\n")
    assert snapshot_manifest(out, raw) == {
        "raw_manifest_sha256": sha256(raw),
        "files": {"coverage.json": {"bytes": 12, "sha256": sha256(out / "coverage.json")}},
    }


def test_follow_waits_until_manifest_publishes_archive(tmp_path, monkeypatch):
    product = PRODUCTS["spot_candles"]
    label = product.first
    name = file_name(product, label)
    key = label.isoformat()
    item = {"label": key, "filename": name, "url": (
        f"https://static.okx.com/cdn/okex/traderecords/candlesticks/daily/{label:%Y%m%d}/{name}"
    )}
    pending = {"files": {}, "missing_catalog": [], "unavailable_cdn": {}}
    (tmp_path / name).touch()
    monkeypatch.setattr(market_data_build, "LAST_LABEL", label)

    def publish(_):
        write_json(tmp_path / "manifest.json", {"products": {"spot_candles": dict(pending, files={key: item})}})

    monkeypatch.setattr(market_data_build.time, "sleep", publish)
    assert list(market_data_build.follow_archives(tmp_path, "spot_candles", pending)) == [(key, item)]
