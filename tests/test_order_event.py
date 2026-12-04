from shippingboapy.models.order_event import OrderEvent, OrderEventCreate
from tests.helpers import API_URL, body


async def test_get_order_event(httpx_mock, client):
    httpx_mock.add_response(
        method="GET",
        url=f"{API_URL}/order_events/3",
        json={"order_event": {"id": 3, "order_id": 123, "level": "info", "title": "Note"}},
    )

    event = await client.order_events.get(3)

    assert isinstance(event, OrderEvent)
    assert event.title == "Note"


async def test_create_order_event(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/order_events", json={"order_event": {"id": 3, "order_id": 123}})

    event = await client.order_events.create(OrderEventCreate(level="info", message="Stock reserved", order_id=123, title="Hexagon"))

    assert event.id == 3
    assert body(httpx_mock.get_request()) == {
        "display_ps_enabled": False,
        "level": "info",
        "message": "Stock reserved",
        "order_id": 123,
        "title": "Hexagon",
    }
