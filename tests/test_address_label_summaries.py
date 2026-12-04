from shippingboapy.models.address_label_summaries import AddressLabelSummaries
from tests.helpers import API_URL


async def test_list_address_label_summaries(httpx_mock, client):
    httpx_mock.add_response(
        method="GET",
        url=f"{API_URL}/address_label_summaries",
        json={"address_label_summaries": [{"id": 1, "order_id": 123, "address_label": {"id": 5, "shipping_ref": "6A123"}}]},
    )

    summaries = await client.address_label_summaries.list()

    assert isinstance(summaries[0], AddressLabelSummaries)
    assert summaries[0].address_label is not None
    assert summaries[0].address_label.shipping_ref == "6A123"
