from shippingboapy.models.filter import Filter, Operator
from shippingboapy.models.product import Product, ProductCreate, ProductStocksInformations
from tests.helpers import API_URL, api, body

PRODUCT = {"id": 77, "user_ref": "SKU-1", "title": "Widget", "ean13": "3700000000001", "stock": 12, "is_pack": False}

STOCKS = {
    "id": 77,
    "available_stock": 10,
    "picked_stock": 1,
    "reserved_stock": 2,
    "stock_in_refill": 0,
    "stock_in_slots": 13,
    "stock_in_transition": 0,
    "theoretical_physical_stock": 13,
    "created_at": "2024-05-01T10:00:00Z",
    "updated_at": "2024-05-01T10:00:00Z",
}


async def test_get_product(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/products/77", json={"product": PRODUCT})

    product = await client.products.get(77)

    assert isinstance(product, Product)
    assert product.user_ref == "SKU-1"
    assert product.stock == 12


async def test_list_products(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("products"), json={"products": [PRODUCT]})

    products = await client.products.list(
        limit=10, offset=0, is_pack=False, search=[Filter(field="user_ref", operator=Operator.EQUALS, value="SKU-1")]
    )

    assert [p.id for p in products] == [77]
    params = httpx_mock.get_request().url.params
    assert params["limit"] == "10"
    assert params["is_pack"] == "false"
    assert params["search[user_ref__eq]"] == "SKU-1"


async def test_list_products_omits_unset_is_pack(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("products"), json={"products": []})

    await client.products.list()

    assert "is_pack" not in httpx_mock.get_request().url.params


async def test_create_product(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/products", json={"product": PRODUCT})

    product = await client.products.create(ProductCreate(user_ref="SKU-1", title="Widget", weight=500))

    assert isinstance(product, Product)
    assert body(httpx_mock.get_request()) == {"user_ref": "SKU-1", "title": "Widget", "weight": 500}


async def test_update_product(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/products/77", json={"product": {**PRODUCT, "title": "New"}})

    product = await client.products.update(77, Product(title="New"))

    assert product.title == "New"
    assert body(httpx_mock.get_request())["title"] == "New"


async def test_delete_product(httpx_mock, client):
    httpx_mock.add_response(method="DELETE", url=f"{API_URL}/products/77", status_code=204)

    assert await client.products.delete(77) is None


async def test_get_product_stocks(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/product_stocks/77", json=STOCKS)

    stocks = await client.products.get_product_stocks(77)

    assert isinstance(stocks, ProductStocksInformations)
    assert stocks.available_stock == 10


async def test_update_by_key_sends_stock(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/products/user_ref/SKU-1", json={"product": PRODUCT})

    await client.products.update_by_key("user_ref", "SKU-1", stock=5)

    assert body(httpx_mock.get_request()) == {"stock": 5}


async def test_get_product_stocks_for_a_logistic_unit(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/product_stocks/77?product_logistic_unit_id=3", json=STOCKS)

    stocks = await client.products.get_product_stocks(77, product_logistic_unit_id=3)

    assert stocks.theoretical_physical_stock == 13


async def test_update_by_key_sends_physical_stock(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/products/ean13/3700000000001", json={"product": PRODUCT})

    product = await client.products.update_by_key("ean13", "3700000000001", physical_stock=8)

    assert isinstance(product, Product)
    assert body(httpx_mock.get_request()) == {"physical_stock": 8}
