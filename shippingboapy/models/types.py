from typing import Annotated
from datetime import datetime, timezone
from pydantic import BeforeValidator, PlainSerializer

def parse_shippingbo_datetime(value: str | datetime | None) -> datetime | None:
    """Parse a Shippingbo datetime string into a datetime object.

    The API returns "2018-07-06T15:54:13+00:00"; a trailing "Z" is accepted too
    (datetime.fromisoformat only understands it from Python 3.11).
    """
    if value is None or isinstance(value, datetime):
        return value
    if value.endswith(("Z", "z")):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value)

def serialize_shippingbo_datetime(value: datetime | None) -> str | None:
    """Serialize a datetime object into a Shippingbo datetime string (UTC, "Z" suffix).

    Naive datetimes are taken as UTC; aware ones are converted to UTC.
    """
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    return value.strftime("%Y-%m-%dT%H:%M:%SZ")

ShippingboDateTime = Annotated[datetime, BeforeValidator(parse_shippingbo_datetime), PlainSerializer(serialize_shippingbo_datetime, return_type=str)]
