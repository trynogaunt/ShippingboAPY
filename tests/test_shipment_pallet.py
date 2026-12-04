from shippingboapy.models.shipment_pallet import Pallet
from tests.helpers import API_URL

PALLET = {
    "id": 1,
    "label_ref": "PAL-1",
    "state": "open",
    "created_at": "2024-05-01T10:00:00Z",
    "updated_at": "2024-05-01T10:00:00Z",
    "packages": [{"package_id": 8, "order_id": 123, "state": "shipped"}],
}


async def test_get_shipment_pallet(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/shipment_pallets/1", json={"shipment_pallet": PALLET})

    pallet = await client.shipment_pallets.get(1)

    assert isinstance(pallet, Pallet)
    assert pallet.packages[0].package_id == 8


async def test_list_shipment_pallets(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/shipment_pallets", json={"shipment_pallets": [PALLET]})

    assert [p.id for p in await client.shipment_pallets.list()] == [1]
