from datetime import UTC, datetime
from email.utils import format_datetime


def http_date_from_ms(timestamp_ms: int) -> str:
    if timestamp_ms <= 0:
        return format_datetime(datetime.fromtimestamp(0, UTC), usegmt=True)
    return format_datetime(datetime.fromtimestamp(timestamp_ms / 1000, UTC), usegmt=True)


def iso_date_from_ms(timestamp_ms: int) -> str:
    if timestamp_ms <= 0:
        return datetime.fromtimestamp(0, UTC).isoformat().replace("+00:00", "Z")
    return datetime.fromtimestamp(timestamp_ms / 1000, UTC).isoformat().replace("+00:00", "Z")
