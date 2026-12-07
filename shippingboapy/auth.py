"""OAuth calls to https://oauth.shippingbo.com (token, token information).

Reference: https://developer.shippingbo.com/docs/api/x0dhn76sky84t-authentication-api
"""
from dataclasses import dataclass
import inspect
import time
from typing import Any, Awaitable, Callable

import httpx

from shippingboapy.config import ShippingBoConfig
from shippingboapy.exceptions import AuthenticationError, BadRequestError, TokenRefreshError, UnauthorizedError

DEFAULT_TOKEN_INFO_URL = "https://oauth.shippingbo.com/oauth/token/info"

# A token is refreshed this many seconds before its expiry, so that it does not
# expire between the check and the request.
EXPIRY_MARGIN_SECONDS = 60


@dataclass
class TokenData:
    access_token: str
    token_type: str
    expires_in: int
    refresh_token: str
    scope: str
    created_at: int | None


def token_to_dict(token_data: TokenData) -> dict[str, Any]:
    """Convert TokenData to a dictionary."""
    return {
        "access_token": token_data.access_token,
        "token_type": token_data.token_type,
        "expires_in": token_data.expires_in,
        "refresh_token": token_data.refresh_token,
        "scope": token_data.scope,
        "created_at": token_data.created_at
    }


def _token_from_response(payload: dict[str, Any]) -> TokenData:
    created_at = payload.get("created_at")
    return TokenData(
        access_token=payload["access_token"],
        token_type=payload["token_type"],
        expires_in=payload["expires_in"],
        refresh_token=payload["refresh_token"],
        scope=payload["scope"],
        created_at=int(created_at) if created_at is not None else int(time.time()),
    )


async def get_remaining_token_lifetime(token_data: TokenData) -> int:
    """Time remaining before the token expires. Returns -1 if the token is unknown or expired."""
    if token_data.created_at is None or token_data.expires_in is None:
        return -1
    now = int(time.time())
    return (token_data.created_at + token_data.expires_in) - now


# Lifetime given to a token ShippingBo reports as non-expiring (expires_in: null).
NON_EXPIRING_LIFETIME = 10 * 365 * 24 * 3600


def apply_token_information(token_data: TokenData, token_info: dict[str, Any]) -> None:
    """Align ``token_data`` on a /oauth/token/info answer: lifetime left and scopes.

    ShippingBo answers ``expires_in`` (lifetime left, in seconds) and ``scope``; its documentation
    names them ``expires_in_seconds`` and ``scopes``, which are read as a fallback. A token with no
    lifetime at all counts as expired; ``expires_in: null`` means a token that does not expire.
    """
    for key in ("expires_in", "expires_in_seconds"):
        if key in token_info:
            left = token_info[key]
            token_data.expires_in = NON_EXPIRING_LIFETIME if left is None else int(left)
            break
    else:
        token_data.expires_in = 0
    scopes = token_info.get("scope", token_info.get("scopes", []))
    token_data.scope = " ".join(scopes) if isinstance(scopes, list) else str(scopes or "")
    token_data.created_at = int(time.time())


async def is_token_expired(token_data: TokenData, session: httpx.AsyncClient, info_url: str = DEFAULT_TOKEN_INFO_URL) -> bool:
    """Whether the token is expired or about to expire.

    When its age is unknown (``created_at`` is None, e.g. a token loaded from storage),
    ShippingBo is asked through /oauth/token/info. A token it rejects counts as expired.
    """
    if token_data.created_at is None or token_data.expires_in is None:
        try:
            token_info = await get_token_information(token_data.access_token, session, url=info_url)
        except (UnauthorizedError, BadRequestError):
            return True
        apply_token_information(token_data, token_info)

    return await get_remaining_token_lifetime(token_data) <= EXPIRY_MARGIN_SECONDS


async def get_token(auth_code: str, session: httpx.AsyncClient, config: ShippingBoConfig, headers: dict[str, Any] | None = None) -> TokenData | None:
    """
    Exchange an authorization code for an access token and a refresh token.
    Args:
        auth_code (str): The authorization code to use for obtaining the access token.
        session (httpx.AsyncClient): The HTTP client session to use for making the request.
        config (ShippingBoConfig): The configuration object containing necessary parameters.
        headers (dict[str, Any] | None): Optional headers to include in the request.
    Returns:
        TokenData | None: The token data if the request is successful, otherwise None.
    Raises:
        BadRequestError: If the request is malformed or contains invalid parameters.
        UnauthorizedError: If the request is unauthorized.
        AuthenticationError: If there is an error obtaining the token.
    """
    payload = {
        'grant_type': 'authorization_code',
        'code': auth_code,
        'client_id': config.client_id,
        'client_secret' : config.client_secret,
        'redirect_uri': config.redirect_uri
    }

    response = await session.post(config.auth_url, json=payload, headers=headers)

    if response.status_code == 200:
        return _token_from_response(response.json())
    if response.status_code == 400:
        raise BadRequestError(status_code=response.status_code, message=f"Bad request: {response.text}")
    if response.status_code == 401:
        raise UnauthorizedError(status_code=response.status_code, message=f"Unauthorized access: {response.text}")
    raise AuthenticationError(f"Failed to get token: {response.status_code} - {response.text}")


async def refresh_token(refresh_token: str,
                        session: httpx.AsyncClient,
                        config: ShippingBoConfig,
                        headers: dict[str, Any] | None = None,
                        on_refresh: Callable[[TokenData], Awaitable[None] | None] | None = None) -> TokenData:
    """
    Refresh the access token using the refresh token.

    ShippingBo returns a new refresh token each time: the caller must keep it,
    which is what ``on_refresh`` is for.
    Args:
        refresh_token (str): The refresh token to use for refreshing the access token.
        session (httpx.AsyncClient): The HTTP client session to use for making the request.
        config (ShippingBoConfig): The configuration object containing necessary parameters.
        headers (dict[str, Any] | None): Optional headers to include in the request.
        on_refresh (Callable[[TokenData], Awaitable[None] | None] | None): Optional callback, sync or async, called with the new TokenData after a successful refresh.
    Returns:
        TokenData: The new token data if the refresh is successful.
    Raises:
        TokenRefreshError: If there is an error refreshing the token.
    """
    payload = {
        'grant_type': 'refresh_token',
        'refresh_token': refresh_token,
        'client_id': config.client_id,
        'client_secret': config.client_secret,
        'redirect_uri': config.redirect_uri
    }

    response = await session.post(config.auth_url, json=payload, headers=headers)
    if response.status_code != 200:
        raise TokenRefreshError(f"Failed to refresh token: {response.status_code} - {response.text}")

    token = _token_from_response(response.json())
    if on_refresh is not None:
        result = on_refresh(token)
        if inspect.isawaitable(result):
            await result
    return token


async def get_token_information(access_token: str, session: httpx.AsyncClient, url: str = DEFAULT_TOKEN_INFO_URL) -> dict[str, Any]:
    """
    Get information about the access token (GET /oauth/token/info).
    Args:
        access_token (str): The access token to get information about.
        session (httpx.AsyncClient): The HTTP client session to use for making the request.
        url (str): The token information endpoint.
    Returns:
        dict[str, Any]: resource_owner_id, scope, expires_in (lifetime left, in seconds), application, created_at.
    Raises:
        BadRequestError: If the request is malformed or contains invalid parameters.
        UnauthorizedError: If the token is invalid or expired.
        AuthenticationError: If there is an error obtaining the token information.
    """
    response = await session.get(url=url, headers={'Authorization': f'Bearer {access_token}'})

    if response.status_code == 200:
        return response.json()
    if response.status_code == 400:
        raise BadRequestError(status_code=response.status_code, message=f"Bad request: {response.text}")
    if response.status_code == 401:
        raise UnauthorizedError(status_code=response.status_code, message=f"Unauthorized access: {response.text}")
    raise AuthenticationError(f"Failed to get token information: {response.status_code} - {response.text}")
