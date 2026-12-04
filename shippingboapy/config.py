from importlib.metadata import PackageNotFoundError, version

from pydantic import BaseModel, ConfigDict


def _default_user_agent() -> str:
    try:
        return f"shippingboapy/{version('shippingboapy')}"
    except PackageNotFoundError:
        return "shippingboapy"


class ShippingBoConfig(BaseModel):
    """Client settings.

    Built only from explicit values: environment variables are never read, so a
    generic ``API_URL`` or ``TIMEOUT`` set for another service cannot leak in.
    """

    model_config = ConfigDict(validate_assignment=True)

    app_id: str
    api_version: str
    client_secret: str
    client_id: str
    auth_url: str = "https://oauth.shippingbo.com/oauth/token"
    token_info_url: str = "https://oauth.shippingbo.com/oauth/token/info"
    api_url: str = "https://app.shippingbo.com"
    staging_api_url: str = "https://oms-staging.shippingbo.com"
    redirect_uri: str = "urn:ietf:wg:oauth:2.0:oob"
    # ShippingBo asks for "YourOauthApplicationName/Version".
    user_agent: str = _default_user_agent()
    timeout: int = 30
    # Retries of idempotent requests (GET, HEAD, OPTIONS, PUT, DELETE) after a
    # 5xx or a network error, and of any request after a 429.
    max_retries: int = 3
    retry_backoff_factor: float = 0.5
    # Wait after a 429 without Retry-After: rate_limit_backoff * 2**n seconds,
    # capped at rate_limit_max_wait (ShippingBo limits are per minute).
    rate_limit_backoff: float = 5.0
    rate_limit_max_wait: float = 60.0
    # Maximum number of requests in flight at once (None: no limit).
    max_concurrency: int | None = None
