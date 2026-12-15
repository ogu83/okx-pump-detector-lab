from datetime import date

import pytest

from okx_pump.discovery import Discovery
from okx_pump.guard import assert_before_holdout, timestamp_ms


class NoNetwork:
    def get(self, *args, **kwargs):
        pytest.fail("an unsafe request reached the session")


def test_last_development_minute_allowed():
    assert_before_holdout("2023-05-31T23:59:00Z")


@pytest.mark.parametrize("value", ["2023-06-01T00:00:00Z", "2023-06-01T03:00:00+03:00", 1685577600000])
def test_holdout_refused(value):
    with pytest.raises(ValueError, match="holdout"):
        assert_before_holdout(value)


def test_candle_page_with_unsafe_upper_bound_never_calls_network(tmp_path):
    client = Discovery(tmp_path, NoNetwork())
    with pytest.raises(ValueError, match="holdout"):
        client.candles("BTC-USDT", timestamp_ms("2023-06-01T00:01:00Z"))


@pytest.mark.parametrize("after", [None, 0])
def test_after_is_mandatory_even_when_before_is_safe(tmp_path, after):
    client = Discovery(tmp_path, NoNetwork())
    with pytest.raises(ValueError):
        client.candles("BTC-USDT", after, before=timestamp_ms("2023-05-01T00:00:00Z"))


def test_archive_date_checked_before_network(tmp_path):
    client = Discovery(tmp_path, NoNetwork())
    with pytest.raises(ValueError, match="holdout"):
        client.archive("funding", "BTC-USDT-SWAP", date(2023, 6, 1))


def test_catalog_rejects_holdout_archive_date_before_network(tmp_path):
    client = Discovery(tmp_path, NoNetwork())
    with pytest.raises(ValueError, match="holdout"):
        client.catalog(2, "SPOT", date(2023, 5, 31), date(2023, 6, 1))


def test_unsafe_funding_page_never_calls_network(tmp_path):
    client = Discovery(tmp_path, NoNetwork())
    with pytest.raises(ValueError, match="holdout"):
        client.funding("BTC-USDT-SWAP", timestamp_ms("2023-06-01T00:00:01Z"))
