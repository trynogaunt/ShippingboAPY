import httpx
import pytest

from shippingboapy.auth import TokenData, get_token, get_token_information
from shippingboapy.config import ShippingBoConfig
from shippingboapy.exceptions import AuthenticationError, BadRequestError, UnauthorizedError
from tests.helpers import AUTH_URL, TOKEN_INFO_URL, body, token_payload


@pytest.fixture
def config(credentials: dict[str, str]) -> ShippingBoConfig:
    return ShippingBoConfig(**credentials)


async def test_get_token_exchanges_the_auth_code(httpx_mock, config):
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload(created_at=1700000000))

    async with httpx.AsyncClient() as session:
        token = await get_token("the-code", session, config)

    assert token == TokenData(
        access_token="new-access-token",
        token_type="Bearer",
        expires_in=7200,
        refresh_token="new-refresh-token",
        scope="order product",
        created_at=1700000000,
    )
    sent = body(httpx_mock.get_request())
    assert sent == {
        "grant_type": "authorization_code",
        "code": "the-code",
        "client_id": config.client_id,
        "client_secret": config.client_secret,
        "redirect_uri": "urn:ietf:wg:oauth:2.0:oob",
    }


async def test_get_token_without_created_at_uses_now(httpx_mock, config):
    payload = token_payload()
    del payload["created_at"]
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=payload)

    async with httpx.AsyncClient() as session:
        token = await get_token("the-code", session, config)

    assert token is not None
    assert token.created_at is not None


@pytest.mark.parametrize(
    ("status", "error"),
    [(400, BadRequestError), (401, UnauthorizedError), (500, AuthenticationError)],
)
async def test_get_token_errors(httpx_mock, config, status, error):
    httpx_mock.add_response(method="POST", url=AUTH_URL, status_code=status, json={"error": "invalid_grant"})

    async with httpx.AsyncClient() as session:
        with pytest.raises(error):
            await get_token("bad-code", session, config)


async def test_get_token_information(httpx_mock):
    info = {"resource_owner_id": 1, "scopes": ["order"], "expires_in_seconds": 1200}
    httpx_mock.add_response(method="GET", url=TOKEN_INFO_URL, json=info)

    async with httpx.AsyncClient() as session:
        assert await get_token_information("tok", session) == info

    assert httpx_mock.get_request().headers["Authorization"] == "Bearer tok"


@pytest.mark.parametrize(("status", "error"), [(400, BadRequestError), (401, UnauthorizedError)])
async def test_get_token_information_errors(httpx_mock, status, error):
    httpx_mock.add_response(method="GET", url=TOKEN_INFO_URL, status_code=status)

    async with httpx.AsyncClient() as session:
        with pytest.raises(error):
            await get_token_information("tok", session)
