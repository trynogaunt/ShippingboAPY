from shippingboapy.models.kit_component import KitComponent, KitComponentCreate, KitComponentUpdate
from tests.helpers import API_URL, api, body

COMPONENT = {"id": 1, "kit_product_id": 10, "product_id": 20, "quantity": 3}


async def test_create(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/kit_components", json={"kit_component": COMPONENT})

    component = await client.kit_components.create(KitComponentCreate(kit_product_id=10, product_id=20, quantity=3))

    assert isinstance(component, KitComponent)
    assert body(httpx_mock.get_request()) == {"kit_product_id": 10, "product_id": 20, "quantity": 3}


async def test_get(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/kit_components/1", json={"kit_component": COMPONENT})

    assert (await client.kit_components.get(1)).quantity == 3


async def test_get_for_kit(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("kit_components"), json={"kit_components": [COMPONENT]})

    components = await client.kit_components.get_for_kit(10)

    assert [c.id for c in components] == [1]
    assert httpx_mock.get_request().url.params["kit_product_id"] == "10"


async def test_update_from_dict(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/kit_components/1", json={"kit_component": {**COMPONENT, "quantity": 5}})

    await client.kit_components.update(1, {"quantity": 5})

    assert body(httpx_mock.get_request()) == {"quantity": 5}


async def test_update(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/kit_components/1", json={"kit_component": {**COMPONENT, "quantity": 5}})

    component = await client.kit_components.update(1, KitComponentUpdate(quantity=5))

    assert component.quantity == 5
    assert body(httpx_mock.get_request()) == {"quantity": 5}


async def test_delete(httpx_mock, client):
    httpx_mock.add_response(method="DELETE", url=f"{API_URL}/kit_components/1", status_code=204)

    await client.kit_components.delete(1)
