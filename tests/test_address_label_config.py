from shippingboapy.models.address_label_config import AddressLabelConfig, AddressLabelConfigDetails
from shippingboapy.models.filter import Filter, Operator
from tests.helpers import API_URL, api

CONFIG = {
    "id": 2,
    "type": "Colissimo",
    "name": "Colissimo FR",
    "archived": False,
    "ready": True,
    "sender_country": "FR",
    "label_credential_id": 3,
    "label_credential_name": "Main",
    "created_at": "2024-05-01T10:00:00Z",
    "updated_at": "2024-05-01T10:00:00Z",
}


async def test_list_address_label_configs(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api("address_label_configs"), json={"address_label_configs": [CONFIG]})

    configs = await client.address_label_configs.list(search=[Filter(field="archived", operator=Operator.EQUALS, value=False)])

    assert isinstance(configs[0], AddressLabelConfig)
    assert httpx_mock.get_request().url.params["search[archived__eq]"] == "false"


async def test_get_address_label_config(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/address_label_configs/2", json={"address_label_config": CONFIG})

    config = await client.address_label_configs.get(2)

    assert isinstance(config, AddressLabelConfigDetails)
    assert config.name == "Colissimo FR"
