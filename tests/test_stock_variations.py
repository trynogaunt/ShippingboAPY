import pytest
from pydantic import ValidationError

from shippingboapy.exceptions import ServerError
from shippingboapy.models.stock_variation import BulkStockVariation, StockVariation, StockVariationCreate
from tests.helpers import API_URL, body

RESULT = {"id": 9, "product_id": 77, "stock": 15, "created_at": "2024-05-01T10:00:00+00:00", "updated_at": "2024-05-01T10:00:00+00:00"}


async def test_create_by_product_id(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/stock_variations", json={"stock_variation": RESULT})

    result = await client.stock_variations.create(StockVariationCreate(product_id=77, variation=3, reason="restock"))

    assert isinstance(result, StockVariation)
    assert result.stock == 15
    assert body(httpx_mock.get_request()) == {"product_id": 77, "variation": 3, "reason": "restock"}


async def test_create_by_sku(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/stock_variations", json=RESULT)

    await client.stock_variations.create(StockVariationCreate.by_user_ref("SKU-1", -2))

    assert body(httpx_mock.get_request()) == {"product_key": "user_ref", "user_ref": "SKU-1", "variation": -2}


async def test_create_from_dict_is_validated(client):
    with pytest.raises(ValidationError):
        await client.stock_variations.create({"variation": 1})


@pytest.mark.parametrize(
    "fields",
    [
        {"variation": 1},
        {"variation": 1, "product_id": 77, "product_key": "user_ref", "user_ref": "SKU-1"},
        {"variation": 1, "product_key": "ean13", "user_ref": "SKU-1"},
    ],
    ids=["no-product", "both-ways", "key-without-value"],
)
def test_product_identification_is_checked(fields):
    with pytest.raises(ValidationError):
        StockVariationCreate(**fields)


async def test_variation_is_not_replayed_after_a_server_error(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/stock_variations", status_code=502)

    with pytest.raises(ServerError):
        await client.stock_variations.create(StockVariationCreate(product_id=77, variation=1))

    assert len(httpx_mock.get_requests()) == 1


async def test_perform_variations(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/stock_variations/perform_variations", json={"upload_id": 42})

    upload_id = await client.stock_variations.perform_variations([
        BulkStockVariation(source="Hexagon", source_ref="SKU-1", variation=2),
        {"source": "Hexagon", "source_ref": "SKU-2", "variation": -1, "reason": "sale"},
    ])

    assert upload_id == 42
    assert body(httpx_mock.get_request()) == {
        "stock_variations": [
            {"source": "Hexagon", "source_ref": "SKU-1", "variation": 2},
            {"source": "Hexagon", "source_ref": "SKU-2", "variation": -1, "reason": "sale"},
        ]
    }


async def test_perform_variations_requires_one_identification_way(client):
    with pytest.raises(ValueError, match="same way"):
        await client.stock_variations.perform_variations([
            {"product_id": 77, "variation": 1},
            {"source": "Hexagon", "source_ref": "SKU-2", "variation": 1},
        ])


async def test_perform_variations_requires_rows(client):
    with pytest.raises(ValueError):
        await client.stock_variations.perform_variations([])


def test_bulk_row_needs_source_and_source_ref():
    with pytest.raises(ValidationError):
        BulkStockVariation(source="Hexagon", variation=1)
