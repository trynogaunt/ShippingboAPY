from shippingboapy.models.pack_component import PackComponent, PackComponentCreate
from tests.helpers import API_URL, body

COMPONENT = {"id": 1, "pack_product_id": 10, "component_product_id": 20, "quantity": 2}


async def test_create(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/pack_components", json={"pack_component": COMPONENT})

    component = await client.pack_components.create(PackComponentCreate(pack_product_id=10, component_product_id=20, quantity=2))

    assert component == PackComponent(**COMPONENT)
    assert body(httpx_mock.get_request()) == {"component_product_id": 20, "pack_product_id": 10, "quantity": 2}


async def test_get(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/pack_components/1", json={"pack_component": COMPONENT})

    assert (await client.pack_components.get(1)).quantity == 2


async def test_update(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/pack_components/1", json={"pack_component": {**COMPONENT, "quantity": 4}})

    component = await client.pack_components.update(1, PackComponent(**{**COMPONENT, "quantity": 4}))

    assert component.quantity == 4


async def test_delete(httpx_mock, client):
    httpx_mock.add_response(method="DELETE", url=f"{API_URL}/pack_components/1", status_code=204)

    await client.pack_components.delete(1)
