from shippingboapy.models.address import Address, AddressCreate, AddressUpdate
from tests.helpers import API_URL, body

ADDRESS = {"id": 1, "city": "Strasbourg", "country": "FR", "firstname": "Jean", "lastname": "Dupont"}


async def test_list_addresses(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/addresses", json={"addresses": [ADDRESS]})

    addresses = await client.addresses.list()

    assert [a.id for a in addresses] == [1]
    assert isinstance(addresses[0], Address)


async def test_get_address(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/addresses/1", json={"address": ADDRESS})

    address = await client.addresses.get(1)

    assert isinstance(address, Address)
    assert address.city == "Strasbourg"


async def test_create_address(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/addresses", json={"address": ADDRESS})

    address = await client.addresses.create(AddressCreate(city="Strasbourg", country="FR", firstname="Jean"))

    assert address.id == 1
    sent = body(httpx_mock.get_request())
    assert sent["city"] == "Strasbourg"
    assert sent["country"] == "FR"
    assert sent["firstname"] == "Jean"


async def test_update_address(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/addresses/1", json={"address": {**ADDRESS, "city": "Metz"}})

    address = await client.addresses.update(1, AddressUpdate(city="Metz", country="FR"))

    assert address.city == "Metz"
    assert body(httpx_mock.get_request())["city"] == "Metz"


async def test_delete_address(httpx_mock, client):
    httpx_mock.add_response(method="DELETE", url=f"{API_URL}/addresses/1", status_code=204)

    await client.addresses.delete(1)
