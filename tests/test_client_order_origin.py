from shippingboapy.models.client_order_origin import ClientOrderOrigin, ClientOrderOriginCreate
from tests.helpers import API_URL, body


async def test_create_client_order_origin(httpx_mock, client):
    httpx_mock.add_response(
        method="POST",
        url=f"{API_URL}/client_order_origins",
        json={"client_order_origin": {"id": 4, "display_name": "Hexagon", "name": "hexagon", "from": "API"}},
    )

    origin = await client.client_order_origins.create(ClientOrderOriginCreate(display_name="Hexagon", name="hexagon"))

    assert isinstance(origin, ClientOrderOrigin)
    assert origin.id == 4
    assert body(httpx_mock.get_request()) == {"display_name": "Hexagon", "from": "API", "name": "hexagon"}
