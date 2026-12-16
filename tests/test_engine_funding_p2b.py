import numpy as np

from okx_pump.trades import FUNDING_INTERVAL, funding_credit


def test_late_record_slot_boundary_a_b_c():
    slot = FUNDING_INTERVAL
    records = np.array([slot + 11_000], dtype=np.int64)
    rates = np.array([.001])
    # A: exit bar opens slot - 1 minute, so its close is exactly slot.
    assert funding_credit(slot-60_000, slot, records, rates, "short") == .001
    # B: exit bar opens slot, so its close is slot + 1 minute.
    assert funding_credit(slot-60_000, slot+60_000, records, rates, "short") == .001
    # C: entry bar opens slot - 1 minute, so its close is exactly slot.
    assert funding_credit(slot, slot+60_000, records, rates, "short") == 0.


def test_off_grid_record_and_missing_nominal_slot():
    slot = FUNDING_INTERVAL
    record = np.array([slot+120_000], dtype=np.int64)
    rates = np.array([.002])
    assert funding_credit(slot+60_000, slot+180_000, record, rates, "short") == .002
    assert funding_credit(slot-60_000, slot+180_000, record, rates, "short") is None
