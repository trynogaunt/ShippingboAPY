import asyncio
import logging
import time
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Protocol

import httpx

from shippingboapy.auth import TokenData, get_token, get_token_information, is_token_expired, refresh_token
from shippingboapy.config import ShippingBoConfig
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
    api_error_messages,
)
from shippingboapy.resources.address import AddressResource
from shippingboapy.resources.address_label import AddressLabelResource
from shippingboapy.resources.address_label_config import AddressLabelConfigResource
from shippingboapy.resources.address_label_summaries import AddressLabelSummariesResource
from shippingboapy.resources.background_job import BackgroundJobResource
from shippingboapy.resources.carrier import CarrierResource
from shippingboapy.resources.client_order_origin import ClientOrderOriginResource
from shippingboapy.resources.client_order_source import ClientOrderSourceResource
from shippingboapy.resources.dangerous_good_product_informations import DangerousGoodProductInformationResource
from shippingboapy.resources.kit_component import KitComponentResource
from shippingboapy.resources.logistician_service_config import LogisticianServiceConfigResource
from shippingboapy.resources.order import OrderResource
from shippingboapy.resources.order_dispatch import OrderDispatchResource
from shippingboapy.resources.order_document import OrderDocumentResource
from shippingboapy.resources.order_event import OrderEventResource
from shippingboapy.resources.order_item_product_mapping import OrderItemProductMappingResource
from shippingboapy.resources.order_tag import OrderTagResource
from shippingboapy.resources.pack_component import PackComponentResource
from shippingboapy.resources.package import PackageResource
from shippingboapy.resources.package_picture_config import PackagePictureConfigResource
from shippingboapy.resources.product import ProductResource
from shippingboapy.resources.product_stock_variation import ProductStockVariationResource
from shippingboapy.resources.reseller import ResellerResource
from shippingboapy.resources.reseller_product import ResellerProductResource
from shippingboapy.resources.return_order import ReturnOrderResource
from shippingboapy.resources.shipment import ShipmentResource
from shippingboapy.resources.shipment_pallet import ShipmentPalletResource
from shippingboapy.resources.shipping_method import ShippingMethodResource
from shippingboapy.resources.stock_variation import StockVariationResource
from shippingboapy.resources.update_hook import UpdateHookResource
from shippingboapy.resources.user import UserResource

logger = logging.getLogger("shippingboapy")

# Methods that can be replayed safely after a 5xx or a network error: the first
# attempt may have been processed. POST and PATCH are never replayed in that case,
# to avoid duplicates (an order created twice, a stock variation applied twice).
IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "PUT", "DELETE"})

FIREWALL_MESSAGE = "Request blocked by security policy"


class OnTokenRefreshCallback(Protocol):
    async def __call__(self, token_data: TokenData) -> None: ...


def _retry_after_seconds(response: httpx.Response) -> float | None:
    """Delay asked by a Retry-After header (seconds or HTTP date), if any."""
    value = response.headers.get("Retry-After")
    if value is None:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        return max(0.0, (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError):
        return None


class Client:
    def __init__(self, access_token: str  = "",
                 refresh_token: str = "",
                 app_id: str = "",
                 api_version: str  = "",
                 client_id: str = "",
                 client_secret: str  = "",
                 is_staging: bool = False,
                 on_token_refresh: OnTokenRefreshCallback | None = None,
                 user_agent: str | None = None,
                 max_concurrency: int | None = None):
        """
        Args:
            access_token, refresh_token: Stored OAuth tokens. The age of the access token is
                unknown, so it is checked with /oauth/token/info before the first request.
            app_id, api_version, client_id, client_secret: Application settings.
            is_staging: Use the staging API.
            on_token_refresh: Called (sync or async) with the new TokenData after each refresh.
                ShippingBo issues a new refresh token each time: persist it here.
            user_agent: "YourApplication/Version", required by ShippingBo.
            max_concurrency: Maximum number of requests in flight at once.
        """
        if not app_id:
            raise AuthenticationError("app_id is required")
        if not api_version:
            raise AuthenticationError("api_version is required")
        if not client_id:
            raise AuthenticationError("client_id is required")
        if not client_secret:
            raise AuthenticationError("client_secret is required")

        self.on_token_refresh: Callable[[TokenData], Awaitable[None] | None] | None = on_token_refresh

        self.is_staging = is_staging
        if self.is_staging:
            logger.warning("Using the staging API URL. Make sure this is intentional.")

        config: dict[str, Any] = {
            "app_id": app_id,
            "api_version": api_version,
            "client_id": client_id,
            "client_secret": client_secret,
            "max_concurrency": max_concurrency,
        }
        if user_agent is not None:
            config["user_agent"] = user_agent
        self.config = ShippingBoConfig(**config)

        self.token: TokenData | None = TokenData(
            access_token=str(access_token),
            refresh_token=str(refresh_token),
            token_type= "Bearer",
            expires_in=3600,
            scope="",
            created_at = None
        )
        self.session = httpx.AsyncClient(timeout=self.config.timeout, headers={"User-Agent": self.config.user_agent})
        self._refresh_lock = asyncio.Lock()
        self._semaphore: asyncio.Semaphore | None = asyncio.Semaphore(max_concurrency) if max_concurrency else None

        self.addresses = AddressResource(self)
        self.address_labels = AddressLabelResource(self)
        self.address_label_configs = AddressLabelConfigResource(self)
        self.address_label_summaries = AddressLabelSummariesResource(self)
        self.background_jobs = BackgroundJobResource(self)
        self.carriers = CarrierResource(self)
        self.client_order_origins = ClientOrderOriginResource(self)
        self.client_order_sources = ClientOrderSourceResource(self)
        self.dangerous_goods_product_informations = DangerousGoodProductInformationResource(self)
        self.kit_components = KitComponentResource(self)
        self.logistician_service_configs = LogisticianServiceConfigResource(self)
        self.orders = OrderResource(self)
        self.order_dispatches = OrderDispatchResource(self)
        self.order_documents = OrderDocumentResource(self)
        self.order_events = OrderEventResource(self)
        self.order_item_product_mappings = OrderItemProductMappingResource(self)
        self.order_tags = OrderTagResource(self)
        self.pack_components = PackComponentResource(self)
        self.packages = PackageResource(self)
        self.package_picture_configs = PackagePictureConfigResource(self)
        self.products = ProductResource(self)
        self.product_stock_variations = ProductStockVariationResource(self)
        self.resellers = ResellerResource(self)
        self.reseller_products = ResellerProductResource(self)
        self.return_orders = ReturnOrderResource(self)
        self.shipments = ShipmentResource(self)
        self.shipment_pallets = ShipmentPalletResource(self)
        self.shipping_methods = ShippingMethodResource(self)
        self.stock_variations = StockVariationResource(self)
        self.update_hooks = UpdateHookResource(self)
        self.users = UserResource(self)

    def _set_token(self, token_data: TokenData):
        self.token = token_data

    def token_from_dict(self, token_dict: dict[str, Any]) -> bool:

        key_needed = ["access_token", "refresh_token", "expires_in", "token_type", "scope", "created_at"]
        missing_keys = [k for k in key_needed if k not in token_dict]
        if missing_keys:
            raise ValueError(f"Missing keys in token dictionary: {', '.join(missing_keys)}")

        extra_keys = [k for k in token_dict.keys() if k not in key_needed]
        if extra_keys:
            logger.warning("Extra keys in token dictionary that will be ignored: %s", ", ".join(extra_keys))

        self._set_token(TokenData(
            access_token=token_dict.get("access_token", ""),
            refresh_token=token_dict.get("refresh_token", ""),
            token_type=token_dict.get("token_type", "Bearer"),
            expires_in=token_dict.get("expires_in", 3600),
            scope=token_dict.get("scope", ""),
            created_at=token_dict.get("created_at")
        ))
        return True

    def set_config(self,
                   timeout: int | None = None,
                   max_retries: int | None = None,
                   retry_backoff_factor: float | None = None,
                   redirect_uri: str | None = None,
                   auth_url: str | None = None,
                   api_url: str | None = None,
                   token_info_url: str | None = None,
                   user_agent: str | None = None,
                   rate_limit_backoff: float | None = None,
                   rate_limit_max_wait: float | None = None):
        if timeout is not None:
            self.config.timeout = timeout
            self.session.timeout = httpx.Timeout(timeout)
        if max_retries is not None:
            self.config.max_retries = max_retries
        if retry_backoff_factor is not None:
            self.config.retry_backoff_factor = retry_backoff_factor
        if redirect_uri is not None:
            self.config.redirect_uri = redirect_uri
        if auth_url is not None:
            self.config.auth_url = auth_url
        if api_url is not None:
            self.config.api_url = api_url
        if token_info_url is not None:
            self.config.token_info_url = token_info_url
        if user_agent is not None:
            self.config.user_agent = user_agent
            self.session.headers["User-Agent"] = user_agent
        if rate_limit_backoff is not None:
            self.config.rate_limit_backoff = rate_limit_backoff
        if rate_limit_max_wait is not None:
            self.config.rate_limit_max_wait = rate_limit_max_wait

    async def _process_response(self, response: httpx.Response) -> httpx.Response:
        status = response.status_code
        if 200 <= status < 300:
            return response

        try:
            errors = api_error_messages(response.json())
        except ValueError:
            errors = []
        detail = "; ".join(errors) if errors else response.text

        match status:
            case 400 | 422:
                raise BadRequestError(status, f"Bad request: {detail}", errors)
            case 401:
                raise UnauthorizedError(status, f"Authentication failed: {detail}", errors)
            case 403 if FIREWALL_MESSAGE.lower() in response.text.lower():
                raise FirewallBlockedError(status, f"Blocked by ShippingBo's firewall (WAF), check the IP reputation or contact ShippingBo: {detail}", errors)
            case 403:
                raise ForbiddenError(status, f"Forbidden access: {detail}", errors)
            case 404:
                raise NotFoundError(status, f"Resource not found: {detail}", errors)
            case 409:
                raise ConflictError(status, f"Conflict: {detail}", errors)
            case 429:
                raise RateLimitError(status, f"Rate limit exceeded: {detail}", errors)
            case s if s >= 500:
                raise ServerError(status, f"Server error: {detail}", errors)
            case _:
                raise UnexpectedError(status, f"Unexpected error: {detail}", errors)

    async def _sync_token_info(self):
        """Fetch real token metadata from ShippingBo and align local TokenData."""
        if self.token is None:
            raise AuthenticationError("No token to sync.")
        info = await get_token_information(self.token.access_token, self.session, url=self.config.token_info_url)
        self.token.expires_in = info["expires_in_seconds"]
        self.token.scope = " ".join(info["scopes"]) if isinstance(info["scopes"], list) else info["scopes"]
        self.token.created_at = int(time.time())

    async def _do_refresh(self) -> None:
        """Refresh the token. Must be called with self._refresh_lock held."""
        if self.token is None:
            raise AuthenticationError("Access token is missing. Please authenticate first.")
        try:
            new_token = await refresh_token(self.token.refresh_token, self.session, self.config, on_refresh=self.on_token_refresh)
        except Exception as e:
            raise TokenRefreshError(f"Failed to refresh token: {str(e)}") from e
        self._set_token(new_token)
        logger.info("ShippingBo access token refreshed")

    async def _ensure_valid_token(self) -> None:
        """Refresh the token if it is expired, once for all concurrent requests."""
        if self.token is None:
            raise AuthenticationError("Access token is missing. Please authenticate first.")
        async with self._refresh_lock:
            if await is_token_expired(self.token, self.session, info_url=self.config.token_info_url):
                await self._do_refresh()

    async def _refresh_after_401(self, rejected_access_token: str) -> None:
        """Refresh after a 401, unless another request already replaced the rejected token."""
        async with self._refresh_lock:
            if self.token is not None and self.token.access_token == rejected_access_token:
                await self._do_refresh()

    async def _send(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        if self._semaphore is None:
            return await self.session.request(method, url, **kwargs)
        async with self._semaphore:
            return await self.session.request(method, url, **kwargs)

    def _rate_limit_wait(self, response: httpx.Response, attempt: int) -> float:
        retry_after = _retry_after_seconds(response)
        if retry_after is not None:
            return min(retry_after, self.config.rate_limit_max_wait)
        return min(self.config.rate_limit_backoff * (2 ** (attempt - 1)), self.config.rate_limit_max_wait)

    async def _raw_request(self, method: str, endpoint: str, params: dict[str, Any] | None = None, **kwargs: Any) -> httpx.Response:
        """Send a request to the API.

        - The token is refreshed before the request if it is expired, and once after a 401.
        - 5xx and network errors are retried for idempotent methods only.
        - 429 is retried for every method (the request was not processed), waiting for
          Retry-After when given, else an exponential delay.
        """
        method = method.upper()
        await self._ensure_valid_token()
        assert self.token is not None

        base_url = self.config.staging_api_url if self.is_staging else self.config.api_url
        url = f"{base_url.rstrip('/')}/{endpoint.lstrip('/')}"
        extra_headers = kwargs.pop("headers", {}) or {}
        retryable = method in IDEMPOTENT_METHODS

        refreshed_after_401 = False
        server_attempts = 0
        network_attempts = 0
        rate_limit_attempts = 0

        while True:
            access_token = self.token.access_token
            headers = {
                "Authorization": f"Bearer {access_token}",
                "X-API-VERSION": self.config.api_version,
                "X-API-APP-ID": self.config.app_id,
                "Accept": "application/json",
                **extra_headers
            }

            try:
                response = await self._send(method, url, headers=headers, params=params, **kwargs)
            except httpx.TransportError as e:
                if retryable and network_attempts < self.config.max_retries:
                    network_attempts += 1
                    logger.warning("%s %s: %s, retry %d/%d", method, endpoint, e, network_attempts, self.config.max_retries)
                    await asyncio.sleep(self.config.retry_backoff_factor * (2 ** (network_attempts - 1)))
                    continue
                raise NetworkError(f"{method} {endpoint}: {e}") from e

            status = response.status_code

            if status == 401 and not refreshed_after_401:
                refreshed_after_401 = True
                await self._refresh_after_401(access_token)
                continue

            if status == 429 and rate_limit_attempts < self.config.max_retries:
                rate_limit_attempts += 1
                wait = self._rate_limit_wait(response, rate_limit_attempts)
                logger.warning("%s %s: rate limited, retry %d/%d in %.1fs", method, endpoint, rate_limit_attempts, self.config.max_retries, wait)
                await asyncio.sleep(wait)
                continue

            if status >= 500 and retryable and server_attempts < self.config.max_retries:
                server_attempts += 1
                logger.warning("%s %s: HTTP %d, retry %d/%d", method, endpoint, status, server_attempts, self.config.max_retries)
                await asyncio.sleep(self.config.retry_backoff_factor * (2 ** (server_attempts - 1)))
                continue

            return await self._process_response(response)

    async def _request(self, method: str, endpoint: str, params: dict[str, Any] | None = None, **kwargs: Any) -> Any:

        response = await self._raw_request(method, endpoint, params, **kwargs)
        if not response.content:
            return {}
        return response.json()


    async def _download(self, method: str, endpoint: str, params: dict[str, Any] | None = None, **kwargs: Any) -> bytes:
        kwargs.setdefault("headers", {})["Accept"] = "application/pdf, application/octet-stream, */*"
        response = await self._raw_request(method, endpoint, params, **kwargs)
        return response.content

    async def refresh(self):
        """Force a token refresh."""
        async with self._refresh_lock:
            await self._do_refresh()

    async def get_token_info(self, access_token: str | None = None) -> dict[str, Any]:
        """Information about a token (the client's own token by default)."""
        if self.token is None:
            raise AuthenticationError("Access token is missing. Please authenticate first.")
        try:
            return await get_token_information(access_token or self.token.access_token, self.session, url=self.config.token_info_url)
        except Exception as e:
            raise AuthenticationError(f"Failed to get token information: {str(e)}") from e

    @classmethod
    async def from_auth_code(cls, auth_code: str, app_id: str, api_version: str, client_id: str, client_secret: str, is_staging: bool = False, redirect_uri: str | None = None, headers: dict[str, Any] | None = None, on_token_refresh: OnTokenRefreshCallback | None = None, user_agent: str | None = None, max_concurrency: int | None = None) -> "Client":
        config_dict : dict[str, Any] = {
            "app_id": app_id,
            "api_version": api_version,
            "client_id": client_id,
            "client_secret": client_secret
        }

        if redirect_uri is not None:
            config_dict["redirect_uri"] = redirect_uri
        if user_agent is not None:
            config_dict["user_agent"] = user_agent

        config = ShippingBoConfig(**config_dict)
        async with httpx.AsyncClient(timeout=config.timeout, headers={"User-Agent": config.user_agent}) as session:
            token = await get_token(auth_code, session, config, headers)

        if token is None:
            raise AuthenticationError("Failed to obtain access token with the provided authorization code.")

        client = cls(
            access_token=token.access_token,
            refresh_token=token.refresh_token,
            app_id=config.app_id,
            api_version=config.api_version,
            client_id=config.client_id,
            client_secret=config.client_secret,
            is_staging=is_staging,
            on_token_refresh=on_token_refresh,
            user_agent=user_agent,
            max_concurrency=max_concurrency,
        )
        if redirect_uri is not None:
            client.config.redirect_uri = redirect_uri
        # The token was just issued: no need to ask ShippingBo for its age.
        client._set_token(token)
        return client

    @classmethod
    async def run(cls, access_token: str, refresh_token: str, app_id: str, api_version: str, client_id: str, client_secret: str, is_staging: bool = False, on_token_refresh: OnTokenRefreshCallback | None = None, user_agent: str | None = None, max_concurrency: int | None = None) -> "Client":
        self = cls(
            access_token=access_token,
            refresh_token=refresh_token,
            app_id=app_id,
            api_version=api_version,
            client_id=client_id,
            client_secret=client_secret,
            is_staging=is_staging,
            on_token_refresh=on_token_refresh,
            user_agent=user_agent,
            max_concurrency=max_concurrency,
        )

        await self.refresh()  # Ensure the token is valid and up-to-date

        return self

    async def close(self):
        await self.session.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
