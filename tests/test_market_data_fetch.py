from datetime import date

import pytest

from okx_pump.market_data_archives import ArchiveClient, PRODUCTS, file_name, file_window, sha256


class NoNetwork:
    def get(self, *args, **kwargs):
        pytest.fail("the session was called for a rejected or cached archive")


def test_final_bundle_uses_the_utc_plus_eight_day():
    assert file_window(date(2023, 5, 31)) == (1685462400000, 1685548800000)


def test_june_bundle_refused_before_network(tmp_path):
    client = ArchiveClient(NoNetwork())
    product = PRODUCTS["spot_candles"]
    with pytest.raises(ValueError, match="cutoff"):
        client.download(tmp_path, product, date(2023, 6, 1), {})


def test_resume_uses_the_pinned_archive_without_get(tmp_path):
    client = ArchiveClient(NoNetwork())
    product = PRODUCTS["spot_candles"]
    label = date(2023, 5, 31)
    name = file_name(product, label)
    target = tmp_path / name
    target.write_bytes(b"previously fetched archive")
    item = {"filename": name, "url": f"https://static.okx.com/cdn/okex/traderecords/candlesticks/daily/20230531/{name}",
            "sizeMB": "0.01"}
    pinned = {"label": label.isoformat(), "url": item["url"], "bytes": target.stat().st_size,
              "sha256": sha256(target), "sizeMB": "0.01", "filename": name}
    assert client.download(tmp_path, product, label, item, pinned) == pinned
