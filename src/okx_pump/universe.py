"""Instrument membership for SPEC section 1."""

import re
from collections.abc import Mapping

STABLECOINS = {"DAI", "FDUSD", "TUSD", "USDE", "PYUSD", "USDP", "EURT", "USDC"}
# OKX leveraged token tickers include BTC3L and BTC3S.
LEVERAGED_SUFFIX = re.compile(r"[235][LS]$")


def in_universe(record: Mapping[str, str]) -> bool:
    kind = record.get("instType")
    if kind == "SPOT" and record.get("quoteCcy") == "USDT":
        base = record.get("baseCcy", "")
    elif kind == "SWAP" and record.get("settleCcy") == "USDT" and record.get("ctType") == "linear":
        base = (record.get("uly") or record.get("instFamily") or record.get("instId", "")).partition("-")[0]
    else:
        return False
    return bool(
        base
        and base not in STABLECOINS
        and "USD" not in base
        and not LEVERAGED_SUFFIX.search(base)
    )
