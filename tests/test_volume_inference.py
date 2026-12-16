from okx_pump.volume_inference import infer_turnover_ratio, float_ohlc_equal, quote_volume


def test_typical_price_volume():
    assert quote_volume(5, 1, 2, 3) == 10
    assert quote_volume(5, 1, 2, 3, ctval=0.1) == 1


def test_float_ohlc_equality():
    assert float_ohlc_equal(("27332.799999999999272404",), ("27332.8",))


def test_inference_snaps_and_can_fail():
    assert infer_turnover_ratio([10, 20], [100, 200], [0.01, 0.1, 1]) == 0.1
    assert infer_turnover_ratio([10, 20], [100, 200], [0.01, 1]) != 0.1
    assert infer_turnover_ratio([], [], [0.01, 1]) is None
