from shippingboapy.models.product_stock_variation import ProductStockVariation
from tests.helpers import api

VARIATION = {"id": 1, "product_id": 77, "quantity": -2, "origin": "Hexagon", "reason": "sale"}


async def test_list_product_stock_variations(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("product_stock_variations"), json={"product_stock_variations": [VARIATION]})

    variations = await client.product_stock_variations.list(
        search=[("product_id", "eq", 77), ("user_ref", "in", ["SKU-1", "SKU-2"])]
    )

    assert variations == [ProductStockVariation(**VARIATION)]
    params = httpx_mock.get_request().url.params
    assert params["search[product_id__eq]"] == "77"
    assert params.get_list("search[joins][products][user_ref__in][]") == ["SKU-1", "SKU-2"]
