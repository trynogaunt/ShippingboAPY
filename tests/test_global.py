from datetime import datetime, timedelta, timezone

from pydantic import BaseModel

from shippingboapy.models.types import ShippingboDateTime, parse_shippingbo_datetime, serialize_shippingbo_datetime


def test_parse_serialize_datetime():
    dt = parse_shippingbo_datetime("2019-08-24T14:15:22Z")

    assert dt == datetime(2019, 8, 24, 14, 15, 22, tzinfo=timezone.utc)
    assert serialize_shippingbo_datetime(dt) == "2019-08-24T14:15:22Z"


def test_parse_passes_through_none_and_datetime():
    now = datetime.now(timezone.utc)

    assert parse_shippingbo_datetime(None) is None
    assert parse_shippingbo_datetime(now) is now


def test_parse_keeps_offset():
    dt = parse_shippingbo_datetime("2019-08-24T16:15:22+02:00")

    assert dt is not None
    assert dt.utcoffset() == timedelta(hours=2)


def test_serialize_naive_datetime_as_utc():
    assert serialize_shippingbo_datetime(datetime(2024, 1, 2, 3, 4, 5)) == "2024-01-02T03:04:05Z"


def test_serialize_converts_offsets_to_utc():
    dt = datetime(2024, 1, 2, 5, 4, 5, tzinfo=timezone(timedelta(hours=2)))

    assert serialize_shippingbo_datetime(dt) == "2024-01-02T03:04:05Z"


def test_shippingbo_datetime_annotation_roundtrip():
    class Model(BaseModel):
        at: ShippingboDateTime

    model = Model.model_validate({"at": "2019-08-24T14:15:22Z"})

    assert model.at == datetime(2019, 8, 24, 14, 15, 22, tzinfo=timezone.utc)
    assert model.model_dump(mode="json") == {"at": "2019-08-24T14:15:22Z"}
