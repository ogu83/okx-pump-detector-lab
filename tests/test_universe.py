import pytest

from okx_pump.universe import in_universe


@pytest.mark.parametrize(
    ("record", "expected"),
    [
        ({"instId": "USDC-USDT", "instType": "SPOT", "baseCcy": "USDC", "quoteCcy": "USDT"}, False),
        ({"instId": "USDE-USDT", "instType": "SPOT", "baseCcy": "USDE", "quoteCcy": "USDT"}, False),
        ({"instId": "EURT-USDT", "instType": "SPOT", "baseCcy": "EURT", "quoteCcy": "USDT"}, False),
        ({"instId": "BTC3L-USDT", "instType": "SPOT", "baseCcy": "BTC3L", "quoteCcy": "USDT"}, False),
        ({"instId": "BTC-USDT", "instType": "SPOT", "baseCcy": "BTC", "quoteCcy": "USDT"}, True),
        ({"instId": "USDT-USDC", "instType": "SPOT", "baseCcy": "USDT", "quoteCcy": "USDC"}, False),
        ({"instId": "BTC-USDT-SWAP", "instType": "SWAP", "uly": "BTC-USDT", "settleCcy": "USDT", "ctType": "linear"}, True),
        ({"instId": "BTC-USD-SWAP", "instType": "SWAP", "uly": "BTC-USD", "settleCcy": "BTC", "ctType": "inverse"}, False),
        ({"instId": "BTC-USDT-230630", "instType": "FUTURES", "uly": "BTC-USDT", "settleCcy": "USDT", "ctType": "linear"}, False),
        ({"instId": "USDE-USDT-SWAP", "instType": "SWAP", "uly": "USDE-USDT", "settleCcy": "USDT", "ctType": "linear"}, False),
    ],
)
def test_universe(record, expected):
    assert in_universe(record) is expected
