from shippingboapy.models.carrier import Carrier
from shippingboapy.models.filter import Filter, Operator
from tests.helpers import api


async def test_list_carriers_with_filter(httpx_mock, client):
    httpx_mock.add_response(
        method="GET",
        url=api("carriers"),
        json={"carriers": [{"id": 1, "name": "Colissimo", "generic_name": "colissimo"}]},
    )

    carriers = await client.carriers.list(search=[Filter(field="name", operator=Operator.EQUALS, value="Colissimo")])

    assert carriers == [Carrier(id=1, name="Colissimo", generic_name="colissimo")]
    assert httpx_mock.get_request().url.params["search[name__eq]"] == "Colissimo"
