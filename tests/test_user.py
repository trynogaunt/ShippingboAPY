from shippingboapy.models.user import User
from tests.helpers import API_URL

USER = {"id": "u1", "api_client_id": 447, "email": "ops@example.test", "roles": ["config"]}


async def test_get_user(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/users/u1", json={"user": USER})

    assert await client.users.get("u1") == User(**USER)


async def test_list_users(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/users", json={"users": [USER]})

    assert await client.users.list() == [User(**USER)]
