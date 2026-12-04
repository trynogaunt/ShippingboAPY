from shippingboapy.models.order_tag import OrderTag, OrderTagCreate
from tests.helpers import API_URL, body


async def test_create_order_tag(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/order_tags", json={"order_tag": {"id": 1, "order_id": 123, "value": "hexagon"}})

    tag = await client.order_tags.create(OrderTagCreate(order_id=123, value="hexagon"))

    assert tag == OrderTag(id=1, order_id=123, value="hexagon")
    assert body(httpx_mock.get_request()) == {"order_id": 123, "value": "hexagon"}


async def test_get_order_tag(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/order_tags/1", json={"order_tag": {"id": 1, "order_id": 123, "value": "hexagon"}})

    assert (await client.order_tags.get(1)).value == "hexagon"


async def test_delete_order_tag(httpx_mock, client):
    httpx_mock.add_response(method="DELETE", url=f"{API_URL}/order_tags/1", status_code=204)

    await client.order_tags.delete(1)
