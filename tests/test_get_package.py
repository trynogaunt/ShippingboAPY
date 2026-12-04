from shippingboapy.models.package import Package
from tests.helpers import API_URL, body


async def test_get_package(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/packages/8", json={"package": {"id": 8, "order_id": 123, "total_weight": 900}})

    package = await client.packages.get(8)

    assert isinstance(package, Package)
    assert package.total_weight == 900


async def test_update_package(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/packages/8", json={"package": {"id": 8, "total_weight": 1000}})

    package = await client.packages.update(8, Package(total_weight=1000))

    assert package.total_weight == 1000
    assert body(httpx_mock.get_request()) == {"total_weight": 1000}
