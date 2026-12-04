from shippingboapy.models.address_label import AddressLabel
from tests.helpers import API_URL


async def test_get_address_label(httpx_mock, client):
    httpx_mock.add_response(
        method="GET",
        url=f"{API_URL}/address_labels/5",
        json={"address_label": {"id": 5, "address_label_config_id": 2, "package_id": 8}},
    )

    label = await client.address_labels.get(5)

    assert label == AddressLabel(id=5, address_label_config_id=2, package_id=8)


async def test_get_address_label_file(httpx_mock, client, pdf_bytes):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/address_labels/5/file", content=pdf_bytes)

    assert await client.address_labels.get_file(5) == pdf_bytes
