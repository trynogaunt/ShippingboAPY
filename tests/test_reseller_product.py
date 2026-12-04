import pytest

from shippingboapy.models.reseller_product import ResellerProduct, ResellerProductCreate, ResellerProductUpdate
from tests.helpers import API_URL, api, body

ITEM = {
    "id": 3,
    "reseller_id": 1,
    "product_id": 77,
    "reseller_ref": "AMZ-SKU",
    "active": True,
    "available_stock": 10,
    "physical_stock": 12,
}


async def test_get(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/reseller_products/3", json={"reseller_product": ITEM})

    assert await client.reseller_products.get(3) == ResellerProduct(**ITEM)


async def test_list(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("reseller_products"), json={"reseller_products": [ITEM]})

    items = await client.reseller_products.list(search=[("product_id", "eq", 77)])

    assert [i.id for i in items] == [3]
    assert httpx_mock.get_request().url.params["search[product_id__eq]"] == "77"


async def test_list_requires_product_id(client):
    with pytest.raises(ValueError, match="product_id"):
        await client.reseller_products.list(search=[("reseller_id", "eq", 1)])


async def test_list_with_in_filter(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("reseller_products"), json={"reseller_products": []})

    await client.reseller_products.list(search=[("product_id", "eq", 77), ("reseller_id", "in", [1, 2])])

    assert httpx_mock.get_request().url.params.get_list("search[reseller_id__in][]") == ["1", "2"]


async def test_create(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/reseller_products", json={"reseller_product": ITEM})

    created = await client.reseller_products.create(ResellerProductCreate(reseller_id=1, product_id=77, reseller_ref="AMZ-SKU"))

    assert created.id == 3
    assert body(httpx_mock.get_request()) == {"reseller_id": 1, "product_id": 77, "reseller_ref": "AMZ-SKU"}


async def test_update(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/reseller_products/3", json={"reseller_product": {**ITEM, "active": False}})

    updated = await client.reseller_products.update(3, ResellerProductUpdate(active=False))

    assert updated.active is False
    assert body(httpx_mock.get_request()) == {"active": False}
