"""Shared fixtures.

No test touches the network: every HTTP call goes through pytest-httpx, which
fails the test on any request that was not registered with ``httpx_mock``.

Known bugs are kept as ``xfail(strict=True)`` tests whose reason names the
refactoring lot that fixes them; once fixed they XPASS and fail the run, which
is the cue to drop the marker.
"""
import time

import pytest

from shippingboapy.client import Client
from tests.helpers import (
    ACCESS_TOKEN,
    API_VERSION,
    APP_ID,
    CLIENT_ID,
    CLIENT_SECRET,
    REFRESH_TOKEN,
)


@pytest.fixture
def credentials() -> dict[str, str]:
    return {
        "app_id": APP_ID,
        "api_version": API_VERSION,
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
    }


@pytest.fixture
async def client(credentials: dict[str, str]):
    """Client with a fresh token of known age: no token/info call is made."""
    c = Client(access_token=ACCESS_TOKEN, refresh_token=REFRESH_TOKEN, **credentials)
    assert c.token is not None
    c.token.created_at = int(time.time())
    c.token.expires_in = 3600
    c.set_config(retry_backoff_factor=0, rate_limit_backoff=0)
    yield c
    await c.close()


@pytest.fixture
async def fresh_client(credentials: dict[str, str]):
    """Client as built by the constructor: token of unknown age."""
    c = Client(access_token=ACCESS_TOKEN, refresh_token=REFRESH_TOKEN, **credentials)
    c.set_config(retry_backoff_factor=0, rate_limit_backoff=0)
    yield c
    await c.close()


@pytest.fixture
def pdf_bytes() -> bytes:
    return b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n"
