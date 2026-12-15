"""UTC boundary shared by P0 request builders."""

from datetime import UTC, datetime, timedelta

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def timestamp_ms(ts: str | datetime | int) -> int:
    """Convert an aware datetime or ISO string to Unix milliseconds."""
    if type(ts) is int:
        return ts
    if isinstance(ts, str):
        ts = datetime.fromisoformat(ts)
    if not isinstance(ts, datetime) or ts.utcoffset() is None:
        raise ValueError("expected a timezone-aware timestamp or integer milliseconds")
    return (ts - EPOCH) // timedelta(milliseconds=1)


HOLDOUT_MS = timestamp_ms("2023-06-01T00:00:00Z")


def assert_before_holdout(ts: str | datetime | int) -> None:
    if timestamp_ms(ts) >= HOLDOUT_MS:
        raise ValueError("timestamp reaches the sealed holdout (2023-06-01 UTC)")
