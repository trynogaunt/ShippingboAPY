"""Constants and helpers shared by the tests (importable, unlike conftest)."""
import json
import re
import time
from typing import Any, Callable, TypeVar

import httpx
import pytest

API_URL = "https://app.shippingbo.com"
AUTH_URL = "https://oauth.shippingbo.com/oauth/token"
TOKEN_INFO_URL = "https://oauth.shippingbo.com/oauth/token/info"

APP_ID = "447"
API_VERSION = "1"
CLIENT_ID = "test-client-id"
CLIENT_SECRET = "test-client-secret"
ACCESS_TOKEN = "test-access-token"
REFRESH_TOKEN = "test-refresh-token"

def api(path: str) -> re.Pattern[str]:
    """URL matcher for an API path, whatever its query string."""
    return re.compile(rf"{re.escape(API_URL)}/{re.escape(path.lstrip('/'))}(\?.*)?$")


def body(request: httpx.Request) -> Any:
    """Decoded JSON body of a captured request."""
    return json.loads(request.content)


def token_payload(**overrides: Any) -> dict[str, Any]:
    """Body of a successful /oauth/token response."""
    payload = {
        "access_token": "new-access-token",
        "token_type": "Bearer",
        "expires_in": 7200,
        "refresh_token": "new-refresh-token",
        "scope": "order product",
        "created_at": int(time.time()),
    }
    payload.update(overrides)
    return payload


F = TypeVar("F", bound=Callable[..., Any])


def known_bug(reason: str) -> Callable[[F], F]:
    """Mark a test that documents a known bug, fixed by the lot named in ``reason``.

    Strict xfail: the run fails once the bug is fixed, so the marker gets removed.
    The pytest-httpx teardown checks are relaxed because a buggy client may send
    unexpected requests or skip registered ones.
    """
    def decorate(func: F) -> F:
        func = pytest.mark.httpx_mock(
            assert_all_responses_were_requested=False,
            assert_all_requests_were_expected=False,
        )(func)
        return pytest.mark.xfail(strict=True, reason=reason)(func)
    return decorate
