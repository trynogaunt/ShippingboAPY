import pytest

from shippingboapy.client import Client
from shippingboapy.config import ShippingBoConfig
from tests.helpers import API_URL, AUTH_URL


def test_config_defaults(credentials):
    config = ShippingBoConfig(**credentials)

    assert config.app_id == "447"
    assert config.api_version == "1"
    assert config.auth_url == AUTH_URL
    assert config.api_url == API_URL
    assert config.staging_api_url == "https://oms-staging.shippingbo.com"
    assert config.redirect_uri == "urn:ietf:wg:oauth:2.0:oob"
    assert config.max_retries == 3
    assert config.retry_backoff_factor == 0.5
    assert config.timeout == 30


async def test_set_config(client):
    client.set_config(
        timeout=5,
        max_retries=1,
        retry_backoff_factor=0.1,
        redirect_uri="https://example.test/callback",
        auth_url="https://auth.example.test/token",
        api_url="https://api.example.test",
    )

    assert client.config.timeout == 5
    assert client.session.timeout.read == 5
    assert client.config.max_retries == 1
    assert client.config.retry_backoff_factor == 0.1
    assert client.config.redirect_uri == "https://example.test/callback"
    assert client.config.auth_url == "https://auth.example.test/token"
    assert client.config.api_url == "https://api.example.test"


async def test_client_ignores_generic_environment_variables(monkeypatch, credentials):
    monkeypatch.setenv("API_URL", "https://some-other-service.internal")
    monkeypatch.setenv("TIMEOUT", "1")

    c = Client(access_token="a", refresh_token="r", **credentials)
    try:
        assert c.config.api_url == API_URL
        assert c.config.timeout == 30
    finally:
        await c.close()


@pytest.mark.parametrize("missing", ["app_id", "api_version", "client_id", "client_secret"])
def test_client_requires_credentials(credentials, missing):
    from shippingboapy.exceptions import AuthenticationError

    credentials[missing] = ""
    with pytest.raises(AuthenticationError, match=missing):
        Client(access_token="a", refresh_token="r", **credentials)
