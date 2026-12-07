import asyncio
import time

import httpx
import pytest

from shippingboapy.auth import TokenData
from shippingboapy.client import Client
from shippingboapy.exceptions import (
    AuthenticationError,
    BadRequestError,
    ConflictError,
    FirewallBlockedError,
    ForbiddenError,
    NetworkError,
    NotFoundError,
    RateLimitError,
    ServerError,
    TokenRefreshError,
    UnauthorizedError,
    UnexpectedError,
)
from tests.helpers import (
    ACCESS_TOKEN,
    API_URL,
    AUTH_URL,
    REFRESH_TOKEN,
    TOKEN_INFO_URL,
    api,
    body,
    token_payload,
)

# --- construction -----------------------------------------------------------


async def test_client_from_token(credentials):
    c = Client(access_token=ACCESS_TOKEN, refresh_token=REFRESH_TOKEN, **credentials)
    try:
        assert c.token == TokenData(
            access_token=ACCESS_TOKEN,
            refresh_token=REFRESH_TOKEN,
            token_type="Bearer",
            expires_in=3600,
            scope="",
            created_at=None,
        )
        assert c.config.app_id == credentials["app_id"]
        assert c.config.client_secret == credentials["client_secret"]
    finally:
        await c.close()


async def test_client_from_auth_code(httpx_mock, credentials):
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())

    c = await Client.from_auth_code(auth_code="code", redirect_uri="https://example.test/cb", **credentials)
    try:
        assert c.token is not None
        assert c.token.access_token == "new-access-token"
        assert c.token.refresh_token == "new-refresh-token"
        assert body(httpx_mock.get_request())["redirect_uri"] == "https://example.test/cb"
    finally:
        await c.close()


async def test_client_run_refreshes_at_start(httpx_mock, credentials):
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())

    c = await Client.run(access_token=ACCESS_TOKEN, refresh_token=REFRESH_TOKEN, **credentials)
    try:
        assert c.token is not None
        assert c.token.access_token == "new-access-token"
        assert body(httpx_mock.get_request())["refresh_token"] == REFRESH_TOKEN
    finally:
        await c.close()


async def test_context_manager_closes_session(credentials):
    async with Client(access_token="a", refresh_token="r", **credentials) as c:
        session = c.session
    assert session.is_closed


async def test_token_from_dict(client):
    assert client.token_from_dict(token_payload()) is True
    assert client.token is not None
    assert client.token.access_token == "new-access-token"


async def test_token_from_dict_missing_keys(client):
    with pytest.raises(ValueError, match="refresh_token"):
        client.token_from_dict({"access_token": "a", "expires_in": 1, "token_type": "Bearer", "scope": "", "created_at": 1})


# --- requests ---------------------------------------------------------------


async def test_request_headers_and_url(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={"order": {"id": 1}})

    assert await client._request("GET", "/orders/1") == {"order": {"id": 1}}

    headers = httpx_mock.get_request().headers
    assert headers["Authorization"] == f"Bearer {ACCESS_TOKEN}"
    assert headers["X-API-VERSION"] == "1"
    assert headers["X-API-APP-ID"] == "447"
    assert headers["Accept"] == "application/json"


async def test_request_extra_headers_and_params(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders?limit=5", json={"orders": []})

    await client._request("GET", "orders", params={"limit": 5}, headers={"X-Trace": "abc"})

    assert httpx_mock.get_request().headers["X-Trace"] == "abc"


async def test_staging_url(httpx_mock, credentials):
    httpx_mock.add_response(method="GET", url="https://oms-staging.shippingbo.com/orders/1", json={})

    c = Client(access_token="a", refresh_token="r", is_staging=True, **credentials)
    assert c.token is not None
    c.token.created_at = int(time.time())
    try:
        await c._request("GET", "orders/1")
    finally:
        await c.close()


async def test_empty_body_returns_empty_dict(httpx_mock, client):
    httpx_mock.add_response(method="DELETE", url=f"{API_URL}/orders/1", status_code=204)

    assert await client._request("DELETE", "orders/1") == {}


async def test_download_returns_bytes(httpx_mock, client, pdf_bytes):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/files/1", content=pdf_bytes)

    assert await client._download("GET", "files/1") == pdf_bytes
    assert "application/pdf" in httpx_mock.get_request().headers["Accept"]


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (400, BadRequestError),
        (403, ForbiddenError),
        (404, NotFoundError),
        (409, ConflictError),
        (422, BadRequestError),
        (418, UnexpectedError),
    ],
)
async def test_error_mapping(httpx_mock, client, status, error):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", status_code=status, text="nope")

    with pytest.raises(error) as info:
        await client._request("GET", "orders/1")

    assert info.value.status_code == status


# --- retries ----------------------------------------------------------------


async def test_server_error_is_retried_then_succeeds(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", status_code=502)
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={"ok": True})

    assert await client._request("GET", "orders/1") == {"ok": True}
    assert len(httpx_mock.get_requests()) == 2


async def test_server_error_gives_up_after_max_retries(httpx_mock, client):
    client.set_config(max_retries=2)
    for _ in range(3):
        httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", status_code=500)

    with pytest.raises(ServerError):
        await client._request("GET", "orders/1")

    assert len(httpx_mock.get_requests()) == 3


async def test_post_is_not_retried_on_server_error(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/orders", status_code=500)

    with pytest.raises(ServerError):
        await client._request("POST", "orders", json={})

    assert len(httpx_mock.get_requests()) == 1


async def test_rate_limit_is_retried(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", status_code=429, headers={"Retry-After": "0"})
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={"ok": True})

    assert await client._request("GET", "orders/1") == {"ok": True}


async def test_rate_limit_error_after_retries(httpx_mock, client):
    client.set_config(max_retries=0)
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", status_code=429, is_reusable=True)

    with pytest.raises(RateLimitError):
        await client._request("GET", "orders/1")


async def test_transport_error_is_retried_for_get(httpx_mock, client):
    httpx_mock.add_exception(httpx.ConnectError("connection reset"), method="GET", url=f"{API_URL}/orders/1")
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={"ok": True})

    assert await client._request("GET", "orders/1") == {"ok": True}


# --- token lifecycle ---------------------------------------------------------


# what ShippingBo really answers on /oauth/token/info (checked on 2026-12-04; the documentation
# names the fields expires_in_seconds and scopes)
REAL_TOKEN_INFO = {"resource_owner_id": 7817, "scope": ["order"], "expires_in": 1200,
                   "application": {"id": 976, "uid": "uid"}, "created_at": 1796392469}


async def test_unknown_token_age_is_checked_once(httpx_mock, fresh_client):
    httpx_mock.add_response(method="GET", url=TOKEN_INFO_URL, json=REAL_TOKEN_INFO)
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={}, is_reusable=True)

    await fresh_client._request("GET", "orders/1")
    await fresh_client._request("GET", "orders/1")

    assert fresh_client.token.expires_in == 1200
    assert fresh_client.token.scope == "order"
    assert [r.url.path for r in httpx_mock.get_requests()] == ["/oauth/token/info", "/orders/1", "/orders/1"]


async def test_documented_token_info_fields_are_read_too(httpx_mock, fresh_client):
    httpx_mock.add_response(method="GET", url=TOKEN_INFO_URL, json={"scopes": ["order"], "expires_in_seconds": 1200})
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={})

    await fresh_client._request("GET", "orders/1")

    assert (fresh_client.token.expires_in, fresh_client.token.scope) == (1200, "order")
    assert [r.url.path for r in httpx_mock.get_requests()] == ["/oauth/token/info", "/orders/1"]


async def test_token_info_without_lifetime_counts_as_expired(httpx_mock, fresh_client):
    httpx_mock.add_response(method="GET", url=TOKEN_INFO_URL, json={"scope": ["order"]})
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={})

    await fresh_client._request("GET", "orders/1")

    assert [r.url.path for r in httpx_mock.get_requests()] == ["/oauth/token/info", "/oauth/token", "/orders/1"]


async def test_non_expiring_token_is_not_refreshed(httpx_mock, fresh_client):
    httpx_mock.add_response(method="GET", url=TOKEN_INFO_URL, json={**REAL_TOKEN_INFO, "expires_in": None})
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={})

    await fresh_client._request("GET", "orders/1")

    assert [r.url.path for r in httpx_mock.get_requests()] == ["/oauth/token/info", "/orders/1"]


async def test_sync_token_info_reads_the_real_answer(httpx_mock, fresh_client):
    httpx_mock.add_response(method="GET", url=TOKEN_INFO_URL, json=REAL_TOKEN_INFO)

    await fresh_client._sync_token_info()

    assert (fresh_client.token.expires_in, fresh_client.token.scope) == (1200, "order")


async def test_unknown_expired_token_is_refreshed(httpx_mock, fresh_client):
    httpx_mock.add_response(method="GET", url=TOKEN_INFO_URL, status_code=401, json={"error": "invalid_token"})
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={})

    await fresh_client._request("GET", "orders/1")

    assert httpx_mock.get_request(url=f"{API_URL}/orders/1").headers["Authorization"] == "Bearer new-access-token"


async def test_expired_token_is_refreshed_before_request(httpx_mock, client):
    client.token.created_at = int(time.time()) - 7200
    refreshed: list[TokenData] = []

    async def on_refresh(token: TokenData) -> None:
        refreshed.append(token)

    client.on_token_refresh = on_refresh
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={})

    await client._request("GET", "orders/1")

    assert client.token.access_token == "new-access-token"
    assert [t.refresh_token for t in refreshed] == ["new-refresh-token"]
    assert httpx_mock.get_request(url=f"{API_URL}/orders/1").headers["Authorization"] == "Bearer new-access-token"


async def test_401_triggers_one_refresh_and_replay(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", status_code=401)
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={"ok": True})

    assert await client._request("GET", "orders/1") == {"ok": True}

    replay = httpx_mock.get_requests(url=f"{API_URL}/orders/1")[1]
    assert replay.headers["Authorization"] == "Bearer new-access-token"


async def test_second_401_raises_unauthorized(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", status_code=401, is_reusable=True)
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())

    with pytest.raises(UnauthorizedError):
        await client._request("GET", "orders/1")


async def test_failed_refresh_raises_token_refresh_error(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", status_code=401)
    httpx_mock.add_response(method="POST", url=AUTH_URL, status_code=400, json={"error": "invalid_grant"})

    with pytest.raises(TokenRefreshError):
        await client._request("GET", "orders/1")


async def test_concurrent_requests_refresh_once(httpx_mock, client):
    client.token.created_at = int(time.time()) - 7200

    async def slow_token(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0.01)  # lets the other requests run while the refresh is in flight
        return httpx.Response(200, json=token_payload())

    httpx_mock.add_callback(slow_token, method="POST", url=AUTH_URL, is_reusable=True)
    httpx_mock.add_response(method="GET", url=api("orders/1"), json={}, is_reusable=True)

    await asyncio.gather(*(client._request("GET", "orders/1") for _ in range(3)))

    assert len(httpx_mock.get_requests(url=AUTH_URL)) == 1


# --- user agent ---------------------------------------------------------------


async def test_default_user_agent(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={})

    await client._request("GET", "orders/1")

    assert httpx_mock.get_request().headers["User-Agent"].startswith("shippingboapy")


async def test_custom_user_agent_on_api_and_oauth_calls(httpx_mock, credentials):
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={})

    c = await Client.from_auth_code(auth_code="code", user_agent="Hexagon/1.0", **credentials)
    try:
        await c._request("GET", "orders/1")
    finally:
        await c.close()

    assert [r.headers["User-Agent"] for r in httpx_mock.get_requests()] == ["Hexagon/1.0", "Hexagon/1.0"]


async def test_set_config_user_agent(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={})

    client.set_config(user_agent="Hexagon/2.0")
    await client._request("GET", "orders/1")

    assert httpx_mock.get_request().headers["User-Agent"] == "Hexagon/2.0"


async def test_from_auth_code_does_not_check_the_new_token(httpx_mock, credentials):
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={})

    c = await Client.from_auth_code(auth_code="code", **credentials)
    try:
        await c._request("GET", "orders/1")
    finally:
        await c.close()

    assert [r.url.path for r in httpx_mock.get_requests()] == ["/oauth/token", "/orders/1"]


# --- error bodies -------------------------------------------------------------


async def test_api_error_messages_are_parsed(httpx_mock, client):
    httpx_mock.add_response(
        method="POST",
        url=f"{API_URL}/orders",
        status_code=422,
        json={"errors": {"message": ["origin_ref is missing", "source is missing"]}},
    )

    with pytest.raises(BadRequestError) as info:
        await client._request("POST", "orders", json={})

    assert info.value.errors == ["origin_ref is missing", "source is missing"]
    assert "origin_ref is missing; source is missing" in str(info.value)


async def test_field_errors_are_prefixed(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/orders", status_code=400, json={"errors": {"source_ref": ["has already been taken"]}})

    with pytest.raises(BadRequestError) as info:
        await client._request("POST", "orders", json={})

    assert info.value.errors == ["source_ref: has already been taken"]


async def test_firewall_block(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", status_code=403, text="Request blocked by security policy.")

    with pytest.raises(FirewallBlockedError):
        await client._request("GET", "orders/1")


async def test_plain_forbidden_is_not_a_firewall_block(httpx_mock, client):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", status_code=403, json={"errors": {"message": ["Missing scope"]}})

    with pytest.raises(ForbiddenError) as info:
        await client._request("GET", "orders/1")

    assert not isinstance(info.value, FirewallBlockedError)


def test_unauthorized_is_an_authentication_error():
    assert issubclass(UnauthorizedError, AuthenticationError)


# --- retry policy -------------------------------------------------------------


@pytest.fixture
def sleeps(monkeypatch) -> list[float]:
    """Records asyncio.sleep delays without waiting."""
    recorded: list[float] = []

    async def fake_sleep(delay: float) -> None:
        recorded.append(delay)

    monkeypatch.setattr("shippingboapy.client.asyncio.sleep", fake_sleep)
    return recorded


async def test_patch_is_not_retried_on_server_error(httpx_mock, client):
    httpx_mock.add_response(method="PATCH", url=f"{API_URL}/orders/1", status_code=503)

    with pytest.raises(ServerError):
        await client._request("PATCH", "orders/1", json={"state": "closed"})

    assert len(httpx_mock.get_requests()) == 1


async def test_post_is_retried_on_rate_limit(httpx_mock, client):
    httpx_mock.add_response(method="POST", url=f"{API_URL}/orders", status_code=429)
    httpx_mock.add_response(method="POST", url=f"{API_URL}/orders", json={"order": {"id": 1}})

    assert await client._request("POST", "orders", json={}) == {"order": {"id": 1}}


async def test_rate_limit_backoff_without_retry_after(httpx_mock, client, sleeps):
    client.set_config(rate_limit_backoff=5, rate_limit_max_wait=12, max_retries=3)
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders", status_code=429, is_reusable=True)

    with pytest.raises(RateLimitError):
        await client._request("GET", "orders")

    assert sleeps == [5, 10, 12]
    assert len(httpx_mock.get_requests()) == 4


async def test_rate_limit_waits_for_retry_after_seconds(httpx_mock, client, sleeps):
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders", status_code=429, headers={"Retry-After": "7"})
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders", json={})

    await client._request("GET", "orders")

    assert sleeps == [7]


async def test_rate_limit_waits_for_retry_after_date(httpx_mock, client, sleeps):
    from datetime import datetime, timedelta, timezone
    from email.utils import format_datetime

    at = datetime.now(timezone.utc) + timedelta(seconds=30)
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders", status_code=429, headers={"Retry-After": format_datetime(at, usegmt=True)})
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders", json={})

    await client._request("GET", "orders")

    assert 25 <= sleeps[0] <= 30


async def test_retry_after_is_capped(httpx_mock, client, sleeps):
    client.set_config(rate_limit_max_wait=20)
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders", status_code=429, headers={"Retry-After": "3600"})
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders", json={})

    await client._request("GET", "orders")

    assert sleeps == [20]


async def test_server_error_backoff(httpx_mock, client, sleeps):
    client.set_config(retry_backoff_factor=0.5, max_retries=2)
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders", status_code=500, is_reusable=True)

    with pytest.raises(ServerError):
        await client._request("GET", "orders")

    assert sleeps == [0.5, 1.0]


async def test_network_error_gives_up_with_network_error(httpx_mock, client):
    client.set_config(max_retries=1)
    httpx_mock.add_exception(httpx.ReadTimeout("slow"), method="GET", url=f"{API_URL}/orders", is_reusable=True)

    with pytest.raises(NetworkError):
        await client._request("GET", "orders")

    assert len(httpx_mock.get_requests()) == 2


async def test_post_is_not_retried_on_network_error(httpx_mock, client):
    httpx_mock.add_exception(httpx.ConnectError("reset"), method="POST", url=f"{API_URL}/orders")

    with pytest.raises(NetworkError):
        await client._request("POST", "orders", json={})

    assert len(httpx_mock.get_requests()) == 1


# --- token lifecycle (continued) ----------------------------------------------


async def test_token_about_to_expire_is_refreshed(httpx_mock, client):
    client.token.created_at = int(time.time()) - client.token.expires_in + 30
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload())
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={})

    await client._request("GET", "orders/1")

    assert client.token.access_token == "new-access-token"


async def test_token_info_url_comes_from_config(httpx_mock, fresh_client):
    fresh_client.set_config(token_info_url="https://oauth.example.test/oauth/token/info")
    httpx_mock.add_response(method="GET", url="https://oauth.example.test/oauth/token/info", json={"scope": [], "expires_in": 600})
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={})

    await fresh_client._request("GET", "orders/1")


async def test_refreshed_token_keeps_server_created_at(httpx_mock, client):
    client.token.created_at = 0
    issued_at = int(time.time()) - 5
    httpx_mock.add_response(method="POST", url=AUTH_URL, json=token_payload(created_at=issued_at))
    httpx_mock.add_response(method="GET", url=f"{API_URL}/orders/1", json={})

    await client._request("GET", "orders/1")

    assert client.token.created_at == issued_at


async def test_concurrent_401_refresh_once(httpx_mock, client):
    async def slow_token(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0.01)
        return httpx.Response(200, json=token_payload())

    def api_call(request: httpx.Request) -> httpx.Response:
        if request.headers["Authorization"] == f"Bearer {ACCESS_TOKEN}":
            return httpx.Response(401)
        return httpx.Response(200, json={})

    httpx_mock.add_callback(slow_token, method="POST", url=AUTH_URL, is_reusable=True)
    httpx_mock.add_callback(api_call, method="GET", url=f"{API_URL}/orders/1", is_reusable=True)

    await asyncio.gather(*(client._request("GET", "orders/1") for _ in range(3)))

    assert len(httpx_mock.get_requests(url=AUTH_URL)) == 1


async def test_max_concurrency(httpx_mock, credentials):
    c = Client(access_token=ACCESS_TOKEN, refresh_token=REFRESH_TOKEN, max_concurrency=2, **credentials)
    c.token.created_at = int(time.time())
    in_flight = 0
    peak = 0

    async def slow(request: httpx.Request) -> httpx.Response:
        nonlocal in_flight, peak
        in_flight += 1
        peak = max(peak, in_flight)
        await asyncio.sleep(0.01)
        in_flight -= 1
        return httpx.Response(200, json={})

    httpx_mock.add_callback(slow, method="GET", url=f"{API_URL}/orders/1", is_reusable=True)
    try:
        await asyncio.gather(*(c._request("GET", "orders/1") for _ in range(6)))
    finally:
        await c.close()

    assert peak == 2
