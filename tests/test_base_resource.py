"""Shared machinery of the resources: search and sort parameters, pagination, bodies."""
from datetime import datetime, timezone

import pytest

from shippingboapy.models.filter import Filter, Operator, ProductVariationStockFilter
from shippingboapy.models.order import ArchivedOrder, OrderSummary
from shippingboapy.models.product import Product
from shippingboapy.resources.base_resource import (
    BaseResource,
    _singular,
    build_search_params,
    build_sort_params,
)
from tests.helpers import API_URL, api, body

# --- search -------------------------------------------------------------------


def test_search_accepts_filters_and_tuples():
    params = build_search_params([
        Filter(field="source", operator=Operator.EQUALS, value="Amazon"),
        ("origin_ref", "eq", "AMZ-1"),
        ("created_at", Operator.GREATER, "2024-05-01"),
    ])

    assert params == [
        ("search[source__eq]", "Amazon"),
        ("search[origin_ref__eq]", "AMZ-1"),
        ("search[created_at__gt][]", "2024-05-01"),
    ]


def test_search_list_values_are_repeated():
    assert build_search_params([("id", "in", [1, 2])]) == [("search[id__in][]", "1"), ("search[id__in][]", "2")]


def test_search_values_are_formatted():
    params = build_search_params([
        ("is_pack", "eq", False),
        ("updated_at", "gt", datetime(2024, 5, 1, 12, 0, tzinfo=timezone.utc)),
    ])

    assert params == [("search[is_pack__eq]", "false"), ("search[updated_at__gt][]", "2024-05-01T12:00:00Z")]


def test_search_uses_the_resource_filter_class():
    params = build_search_params([("title", "contains", "Widget"), ("product_id", "eq", 77)], ProductVariationStockFilter)

    assert params == [("search[joins][products][title__contains]", "Widget"), ("search[product_id__eq]", "77")]


def test_search_rejects_bad_items():
    with pytest.raises(ValueError):
        build_search_params([("state", "eq")])  # type: ignore[list-item]
    with pytest.raises(ValueError):
        build_search_params([("state", "equals", "shipped")])


# --- sort -----------------------------------------------------------------------


def test_sort_accepts_pairs_and_mappings():
    assert build_sort_params([("created_at", "desc"), ("id", "asc")]) == [("sort[created_at]", "desc"), ("sort[id]", "asc")]
    assert build_sort_params({"updated_at": "asc"}) == [("sort[updated_at]", "asc")]
    assert build_sort_params(None) == []


def test_sort_rejects_bad_direction():
    with pytest.raises(ValueError):
        build_sort_params([("created_at", "down")])  # type: ignore[list-item]


# --- envelopes --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("plural", "singular"),
    [
        ("orders", "order"),
        ("addresses", "address"),
        ("order_dispatches", "order_dispatch"),
        ("address_label_summaries", "address_label_summary"),
        ("dangerous_goods_product_informations", "dangerous_goods_product_information"),
    ],
)
def test_singular(plural, singular):
    assert _singular(plural) == singular


def test_envelope_keys_follow_the_last_path_segment():
    class Nested(BaseResource):
        _path = "a/b/order_dispatches"

    assert Nested._envelope_keys() == ["order_dispatch", "order_dispatches"]


# --- list and pagination ------------------------------------------------------------


async def test_list_sends_only_given_parameters(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("orders"), json={"orders": []})

    await client.orders.list()

    assert str(httpx_mock.get_request().url) == f"{API_URL}/orders"


async def test_list_mixes_archived_and_active_orders(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("orders"), json=[{"id": 1}, {"id": 2, "archived": True}])

    orders = await client.orders.list(search=[("state", "eq", "shipped")])

    assert [type(o) for o in orders] == [OrderSummary, ArchivedOrder]
    assert httpx_mock.get_request().url.params.get_list("search[state__eq][]") == ["shipped"]


async def test_iterate_walks_all_pages(httpx_mock, client):
    first = [{"id": i} for i in range(50)]
    second = [{"id": i} for i in range(50, 53)]
    httpx_mock.add_response(method="GET", url=api("orders"), json={"orders": first})
    httpx_mock.add_response(method="GET", url=api("orders"), json={"orders": second})

    ids = [order.id async for order in client.orders.iterate(sort=[("id", "asc")])]

    assert ids == list(range(53))
    requests = httpx_mock.get_requests()
    assert [r.url.params["offset"] for r in requests] == ["0", "50"]
    assert all(r.url.params["limit"] == "50" and r.url.params["sort[id]"] == "asc" for r in requests)


async def test_iterate_stops_on_an_empty_page(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("products"), json={"products": [{"id": 1}, {"id": 2}]})
    httpx_mock.add_response(method="GET", url=api("products"), json={"products": []})

    products = [p async for p in client.products.iterate(page_size=2, is_pack=False)]

    assert [p.id for p in products] == [1, 2]
    assert httpx_mock.get_requests()[1].url.params["is_pack"] == "false"


async def test_iterate_checks_page_size(client):
    with pytest.raises(ValueError):
        [p async for p in client.products.iterate(page_size=51)]


async def test_mandatory_filter_accepts_filter_objects(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("reseller_products"), json={"reseller_products": []})

    await client.reseller_products.list(search=[Filter(field="product_id", operator=Operator.EQUALS, value=77)])


# --- bodies --------------------------------------------------------------------------


async def test_update_from_dict_sends_only_given_fields(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/products/77", json={"product": {"id": 77}})

    await client.products.update(77, {"title": "New"})

    assert body(httpx_mock.get_request()) == {"title": "New"}


async def test_update_from_model_sends_only_set_fields(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/products/77", json={"product": {"id": 77}})

    await client.products.update(77, Product(title="New"))

    assert body(httpx_mock.get_request()) == {"title": "New"}


async def test_create_keeps_model_defaults(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/client_order_origins", json={"client_order_origin": {"id": 1, "display_name": "H", "name": "h"}})

    await client.client_order_origins.create({"display_name": "H", "name": "h"})

    assert body(httpx_mock.get_request()) == {"display_name": "H", "from": "API", "name": "h"}


async def test_create_from_dict_is_validated(client):
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        await client.order_tags.create({"value": "missing order_id"})
