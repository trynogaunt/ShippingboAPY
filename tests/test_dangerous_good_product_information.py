from shippingboapy.models.dangerous_good_product_information import (
    DangerousGoodProductInformation,
    DangerousGoodProductInformationCreate,
    DangerousGoodProductInformationUpdate,
)
from shippingboapy.models.filter import Filter, Operator
from tests.helpers import API_URL, api, body

FIELDS = {
    "category": "LQ",
    "class_code": "3",
    "coefficient": 1.0,
    "label_code": "3",
    "onu_code": "UN1263",
    "packaging_group": "II",
    "packaging_type": "Box",
    "product_description": "Paint",
    "product_id": 77,
    "tunnel_code": "D/E",
    "unit": "L",
}
PATH = "dangerous_goods_product_informations"


async def test_create(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/{PATH}", json={"dangerous_goods_product_information": {**FIELDS, "id": 1}})

    info = await client.dangerous_goods_product_informations.create(DangerousGoodProductInformationCreate(**FIELDS))

    assert isinstance(info, DangerousGoodProductInformation)
    assert info.id == 1
    assert body(httpx_mock.get_request())["onu_code"] == "UN1263"


async def test_get(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/{PATH}/1", json={"dangerous_goods_product_information": {**FIELDS, "id": 1}})

    info = await client.dangerous_goods_product_informations.get(1)

    assert info.unit == "L"


async def test_list(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=api(PATH), json={PATH: [{**FIELDS, "id": 1}]})

    infos = await client.dangerous_goods_product_informations.list(search=[Filter(field="product_id", operator=Operator.EQUALS, value=77)])

    assert [i.id for i in infos] == [1]
    assert httpx_mock.get_request().url.params["search[product_id__eq]"] == "77"


async def test_update(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/{PATH}/1", json={"dangerous_goods_product_information": {**FIELDS, "id": 1, "unit": "KG"}})

    info = await client.dangerous_goods_product_informations.update(1, DangerousGoodProductInformationUpdate(**{**FIELDS, "unit": "KG"}))

    assert info.unit == "KG"
    assert body(httpx_mock.get_request())["unit"] == "KG"


async def test_delete(httpx_mock, client):
    httpx_mock.add_response(method="DELETE", url=f"{API_URL}/{PATH}/1", status_code=204)

    await client.dangerous_goods_product_informations.delete(1)
