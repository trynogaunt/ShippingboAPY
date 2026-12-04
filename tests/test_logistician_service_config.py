from shippingboapy.models.logistician_service_config import LogisticianServiceConfig
from tests.helpers import API_URL


async def test_get_logistician_service_config(httpx_mock, client):
    httpx_mock.add_response(
        method="GET",
        url=f"{API_URL}/logistician_service_configs/matching_service/PredefinedLogistician::GenericLogistician/of/3",
        json={"id": 3, "predefined_logistician_id": 1, "config": {"service_code": "EXP"}},
    )

    config = await client.logistician_service_configs.get(3)

    assert isinstance(config, LogisticianServiceConfig)
    assert config.config is not None
    assert config.config.service_code == "EXP"
