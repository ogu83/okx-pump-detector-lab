from okx_pump.market_data_verify import FUNDING_INTERVAL, match_funding_slots


def test_scheduled_funding_allows_documented_processing_window():
    first = FUNDING_INTERVAL
    second = first + FUNDING_INTERVAL
    third = second + FUNDING_INTERVAL
    expected = {first, second, third}
    # Two records arrive within the window for the first slot. Only one counts.
    observed = {first + 800, first + 45_000, second + 60_000, third + 61_000}

    matched = match_funding_slots(expected, observed)

    assert matched == {first: first + 800, second: second + 60_000}
    assert expected - matched.keys() == {third}
    assert observed.difference(matched.values()) == {first + 45_000, third + 61_000}
