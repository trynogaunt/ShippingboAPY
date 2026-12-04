from shippingboapy.models.order_dispatch import OrderDispatch
from tests.helpers import API_URL

DISPATCH = {"id": 2, "order_id": 123, "state": "dispatched"}


async def test_get_order_dispatch(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/order_dispatches/2", json={"order_dispatch": DISPATCH})

    assert await client.order_dispatches.get(2) == OrderDispatch(**DISPATCH)


async def test_get_order_dispatch_bare(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/order_dispatches/2", json=DISPATCH)

    assert await client.order_dispatches.get(2) == OrderDispatch(**DISPATCH)
