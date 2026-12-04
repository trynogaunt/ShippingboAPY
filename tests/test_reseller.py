from shippingboapy.models.reseller import Reseller
from tests.helpers import API_URL


async def test_get_reseller(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/resellers/1", json={"reseller": {"id": 1, "name": "Amazon"}})

    assert await client.resellers.get(1) == Reseller(id=1, name="Amazon")


async def test_list_resellers(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/resellers", json={"resellers": [{"id": 1, "name": "Amazon"}]})

    assert await client.resellers.list() == [Reseller(id=1, name="Amazon")]
