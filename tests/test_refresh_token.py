import httpx
import pytest

from shippingboapy.auth import TokenData, refresh_token
from shippingboapy.config import ShippingBoConfig
from shippingboapy.exceptions import TokenRefreshError
from tests.helpers import AUTH_URL, body, token_payload


@pytest.fixture
def config(credentials: dict[str, str]) -> ShippingBoConfig:
    return ShippingBoConfig(**credentials)


async def test_refresh_token_sends_the_refresh_grant(httpx_mock, config):
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())

    async with httpx.AsyncClient() as session:
        token = await refresh_token("old-refresh", session, config)

    assert token.access_token == "new-access-token"
    assert token.refresh_token == "new-refresh-token"
    assert token.expires_in == 7200
    assert token.created_at is not None
    assert body(httpx_mock.get_request()) == {
        "grant_type": "refresh_token",
        "refresh_token": "old-refresh",
        "client_id": config.client_id,
        "client_secret": config.client_secret,
        "redirect_uri": config.redirect_uri,
    }


async def test_refresh_token_calls_async_callback(httpx_mock, config):
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())
    received: list[TokenData] = []

    async def on_refresh(token: TokenData) -> None:
        received.append(token)

    async with httpx.AsyncClient() as session:
        token = await refresh_token("old-refresh", session, config, on_refresh=on_refresh)

    assert received == [token]


async def test_refresh_token_accepts_sync_callback(httpx_mock, config):
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())
    received: list[TokenData] = []

    async with httpx.AsyncClient() as session:
        await refresh_token("old-refresh", session, config, on_refresh=received.append)  # type: ignore[arg-type]

    assert len(received) == 1


async def test_refresh_token_failure(httpx_mock, config):
    httpx_mock.add_response(method="POST", url=AUTH_URL, status_code=400, json={"error": "invalid_grant"})
    called = False

    async def on_refresh(token: TokenData) -> None:
        nonlocal called
        called = True

    async with httpx.AsyncClient() as session:
        with pytest.raises(TokenRefreshError):
            await refresh_token("used-refresh", session, config, on_refresh=on_refresh)

    assert not called
