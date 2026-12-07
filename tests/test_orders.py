from datetime import datetime, timezone

from shippingboapy.models.filter import Filter, Operator
from shippingboapy.models.order import (
    ArchivedOrder,
    Order,
    OrderCreate,
    OrderItemCreate,
    OrderItemUpdate,
    OrderSummary,
    OrderUpdate,
    Suborder,
    SuborderItem,
    SuborderSplit,
)
from tests.helpers import API_URL, api, body

ORDER = {
    "id": 123,
    "origin_ref": "AMZ-1",
    "source": "Amazon",
    "source_ref": "402-1",
    "state": "to_be_prepared",
    "created_at": "2024-05-01T10:00:00Z",
    "updated_at": "2024-05-01T10:05:00Z",
    "origin": "Amazon",
    "total_price_cents": 2490,
    "order_items": [
        {
            "id": 9,
            "product_ref": "SKU-1",
            "product_ean": "3700000000001",
            "title": "Widget",
            "quantity": 2,
            "price_tax_included_cents": 1245,
        }
    ],
    "mapped_products": [
        {"id": 5, "order_item_id": 9, "product_id": 77, "quantity": 2, "product_user_ref": "SKU-1"}
    ],
}


def order_create() -> OrderCreate:
    return OrderCreate(
        origin="Hexagon",
        origin_ref="HX-1",
        origin_created_at=datetime(2024, 5, 1, 10, 0, tzinfo=timezone.utc),
        shipping_address_id=42,
        source="Hexagon",
        source_ref="HX-1",
        order_items_attributes=[OrderItemCreate(title="Widget", quantity=1, price_tax_included_cents=1000, product_ref="SKU-1")],
    )


async def test_get_order(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/123", json={"order": ORDER})

    order = await client.orders.get(123)

    assert isinstance(order, Order)
    assert order.id == 123
    assert order.state == "to_be_prepared"
    assert order.created_at == datetime(2024, 5, 1, 10, 0, tzinfo=timezone.utc)
    assert order.order_items is not None and order.order_items[0].quantity == 2
    assert order.mapped_products is not None and order.mapped_products[0].product_id == 77


async def test_get_order_reads_item_sku(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/123", json={"order": ORDER})

    order = await client.orders.get(123)

    assert order.order_items is not None
    assert order.order_items[0].product_ref == "SKU-1"


async def test_list_orders(httpx_mock, client):
    httpx_mock.add_response(
        method="GET",
        url=api("orders"),
        json={"orders": [{"id": 1, "state": "shipped"}, {"id": 2, "archived": True}]},
    )

    orders = await client.orders.list(limit=10, offset=20, sort=[("created_at", "desc")])

    assert isinstance(orders[0], OrderSummary)
    assert isinstance(orders[1], ArchivedOrder)
    params = httpx_mock.get_request().url.params
    assert params["limit"] == "10"
    assert params["offset"] == "20"
    assert params["sort[created_at]"] == "desc"


async def test_list_orders_with_filters(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("orders"), json={"orders": []})

    await client.orders.list(
        search=[
            Filter(field="origin_ref", operator=Operator.EQUALS, value="AMZ-1"),
            Filter(field="updated_at", operator=Operator.GREATER_OR_EQUALS, value="2024-05-01"),
        ]
    )

    params = httpx_mock.get_request().url.params
    assert params["search[origin_ref__eq]"] == "AMZ-1"
    assert params["search[updated_at__gte][]"] == "2024-05-01"


async def test_list_orders_with_in_filter(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("orders"), json={"orders": []})

    await client.orders.list(search=[Filter(field="state", operator=Operator.AMONG, value=["shipped", "closed"])])

    assert httpx_mock.get_request().url.params.get_list("search[state__in][]") == ["shipped", "closed"]


async def test_create_order(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/orders", json={"order": ORDER})

    order = await client.orders.create(order_create())

    assert isinstance(order, Order)
    sent = body(httpx_mock.get_request())
    assert sent["origin_ref"] == "HX-1"
    assert sent["origin_created_at"] == "2024-05-01T10:00:00Z"
    assert sent["shipping_address_id"] == 42
    assert sent["order_items_attributes"] == [{"title": "Widget", "quantity": 1, "price_tax_included_cents": 1000, "product_ref": "SKU-1"}]


async def test_create_order_from_dict(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/orders", json={"order": ORDER})

    await client.orders.create(order_create().model_dump(by_alias=True, exclude_none=True, mode="json"))

    assert "archived" not in body(httpx_mock.get_request())


async def test_update_order(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/orders/123", json={"order": {**ORDER, "state": "closed"}})

    order = await client.orders.update(123, OrderUpdate(state="closed"))

    assert body(httpx_mock.get_request()) == {"state": "closed"}
    assert isinstance(order, Order)
    assert order.state == "closed"


async def test_update_order_from_dict(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/orders/123", json={"order": ORDER})

    await client.orders.update(123, {"state": "closed"})

    assert body(httpx_mock.get_request()) == {"state": "closed"}


async def test_recompute_mapped_products(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/orders/123/recompute_mapped_products", json={"order": ORDER})

    assert isinstance(await client.orders.recompute(123), Order)


async def test_remove_from_run(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/orders/123/remove_from_run", json={"order": ORDER})

    assert isinstance(await client.orders.remove_from_run(123), Order)


async def test_redispatch(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/orders/123/retry_order_dispatch", json={})

    assert await client.orders.redispatch(123) is None


async def test_split(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/orders/123/split_suborder", json={})
    split = SuborderSplit(numberOfTheItem=SuborderItem(item_id=9, product_id=77, quantity=1, sku="SKU-1", title="Widget"))

    await client.orders.split(123, split)

    assert body(httpx_mock.get_request())["numberOfTheItem"]["item_id"] == 9


async def test_get_suborders(httpx_mock, client):
    httpx_mock.add_response(
        method="GET",
        url=f"{API_URL}/orders/123/suborders",
        json={"orders": [{"id": 1, "state": "to_be_prepared", "total_quantity": 2}]},
    )

    suborders = await client.orders.get_suborders(123)

    assert suborders == [Suborder(id=1, state="to_be_prepared", total_quantity=2)]


async def test_update_order_items(httpx_mock, client):
    # POST, as the API reference says (PATCH answers 404)
    httpx_mock.add_response(method="POST", url=f"{API_URL}/orders/123/update_order_items", json={"order": ORDER})

    await client.orders.update_order_items(123, [OrderItemUpdate(id=9, quantity=3), {"id": 10, "quantity": 1}])

    assert body(httpx_mock.get_request()) == {"order_items": [{"id": 9, "quantity": 3}, {"id": 10, "quantity": 1}]}


async def test_update_order_items_sends_the_api_field_names(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/orders/123/update_order_items", json={"order": ORDER})

    await client.orders.update_order_items(123, [OrderItemUpdate(id=9, product_ref="SKU-1", product_ean="3012345678902")])

    assert body(httpx_mock.get_request()) == {"order_items": [{"id": 9, "product_ref": "SKU-1", "product_ean": "3012345678902"}]}


async def test_add_order_item(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/orders/123/order_items", json={"order": ORDER})

    order = await client.orders.add_order_item(123, {"title": "Extra", "quantity": 1, "product_ref": "SKU-2", "source": "Hexagon"})

    assert isinstance(order, Order)
    # a new item has no id yet
    assert body(httpx_mock.get_request()) == {"title": "Extra", "quantity": 1, "product_ref": "SKU-2", "source": "Hexagon"}


def test_order_item_models_use_the_api_field_names():
    """ShippingBo silently ignores unknown fields: product_reference / product_ean13 left the item
    without a reference, never matched to a product."""
    create = OrderItemCreate(product_ref="SKU-1", product_ean="3012345678902").model_dump(by_alias=True, exclude_none=True)
    update = OrderItemUpdate(id=1, product_ref="SKU-1", product_ean="3012345678902").model_dump(by_alias=True, exclude_none=True)
    assert create == {"product_ref": "SKU-1", "product_ean": "3012345678902"}
    assert update == {"id": 1, "product_ref": "SKU-1", "product_ean": "3012345678902"}
    # read back from an API answer
    assert OrderItemUpdate.model_validate({"id": 1, "product_ref": "SKU-1"}).product_ref == "SKU-1"
