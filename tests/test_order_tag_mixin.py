"""Behaviour shared by every resource built on the base_resource mixins."""
import pytest

from shippingboapy.exceptions import NotFoundError
from shippingboapy.models.order_tag import OrderTag
from tests.helpers import API_URL

TAG = {"id": 1, "order_id": 123, "value": "hexagon"}


@pytest.mark.parametrize(
    "payload",
    [{"order_tag": TAG}, {"order_tags": TAG}, TAG],
    ids=["singular-envelope", "path-envelope", "bare"],
)
async def test_unwrap_envelopes(httpx_mock, client, payload):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/order_tags/1", json=payload)

    assert await client.order_tags.get(1) == OrderTag(**TAG)


async def test_not_found_propagates(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/order_tags/404", status_code=404)

    with pytest.raises(NotFoundError):
        await client.order_tags.get(404)
