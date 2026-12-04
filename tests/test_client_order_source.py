from shippingboapy.models.client_order_source import ClientOrderSource, ClientOrderSourceCreate
from tests.helpers import API_URL, body


async def test_create_client_order_source(httpx_mock, client):
    httpx_mock.add_response(
        method="POST",
        url=f"{API_URL}/client_order_sources",
        json={"client_order_source": {"id": 4, "display_name": "Hexagon", "name": "hexagon", "from": "API"}},
    )

    source = await client.client_order_sources.create(ClientOrderSourceCreate(display_name="Hexagon", name="hexagon"))

    assert isinstance(source, ClientOrderSource)
    assert source.id == 4
    assert body(httpx_mock.get_request()) == {"display_name": "Hexagon", "from": "API", "name": "hexagon"}
