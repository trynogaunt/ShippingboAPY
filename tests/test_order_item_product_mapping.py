from shippingboapy.models.filter import Filter, Operator
from shippingboapy.models.order_item_product_mapping import OrderItemProductMapping, OrderItemProductMappingCreate
from tests.helpers import API_URL, api, body

MAPPING = {
    "id": 6,
    "matched_quantity": "1",
    "order_item_field": "product_ref",
    "order_item_value": "AMZ-SKU",
    "product_field": "id",
    "product_value": "77",
}


async def test_create(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/order_item_product_mappings", json={"order_item_product_mapping": MAPPING})
    data = {k: v for k, v in MAPPING.items() if k != "id"}

    mapping = await client.order_item_product_mappings.create(OrderItemProductMappingCreate(**data))

    assert isinstance(mapping, OrderItemProductMapping)
    assert body(httpx_mock.get_request()) == data


async def test_get(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/order_item_product_mappings/6", json={"order_item_product_mapping": MAPPING})

    assert (await client.order_item_product_mappings.get(6)).product_value == "77"


async def test_list(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("order_item_product_mappings"), json={"order_item_product_mappings": [MAPPING]})

    mappings = await client.order_item_product_mappings.list(
        search=[Filter(field="order_item_value", operator=Operator.EQUALS, value="AMZ-SKU")]
    )

    assert [m.id for m in mappings] == [6]


async def test_delete(httpx_mock, client):
    httpx_mock.add_response(method="DELETE", url=f"{API_URL}/order_item_product_mappings/6", status_code=204)

    await client.order_item_product_mappings.delete(6)
