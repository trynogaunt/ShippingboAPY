from typing import Any


class ShippingboAPYException(Exception):
    """Base exception for ShippingboAPY."""


class AuthenticationError(ShippingboAPYException):
    """Raised when authentication fails."""


class TokenExpiredError(AuthenticationError):
    """Raised when the authentication token has expired."""


class TokenRefreshError(AuthenticationError):
    """Raised when there is an error refreshing the authentication token."""


class NetworkError(ShippingboAPYException):
    """Raised when ShippingBo cannot be reached (connection error, timeout...)."""


class WebhookSignatureError(ShippingboAPYException):
    """Raised when a webhook call does not carry a valid X-Shippingbo-Hmac-SHA256 signature."""


class APIRequestError(ShippingboAPYException):
    """Raised when an API request fails.

    Attributes:
        status_code: HTTP status of the response.
        message: Readable message (the API error messages when it sent some).
        errors: Messages from the API body ``{"errors": {"message": [...]}}``.
    """

    def __init__(self, status_code: int, message: str, errors: list[str] | None = None):
        self.status_code = status_code
        self.message = message
        self.errors: list[str] = errors or []
        super().__init__(f"API Request failed with status {status_code}: {message}")


class BadRequestError(APIRequestError):
    """Raised when the API request is malformed or contains invalid parameters."""


class UnauthorizedError(APIRequestError, AuthenticationError):
    """Raised when the API request is unauthorized (401)."""


class ForbiddenError(APIRequestError):
    """Raised when the API request is forbidden."""


class FirewallBlockedError(ForbiddenError):
    """Raised on the 403 "Request blocked by security policy" of ShippingBo's firewall (WAF).

    Not a permission problem: check the reputation of the calling IP and contact ShippingBo.
    """


class NotFoundError(APIRequestError):
    """Raised when the requested resource is not found (or the verb is not allowed on it)."""


class RateLimitError(APIRequestError):
    """Raised when the API rate limit is still exceeded after the retries."""


class ServerError(APIRequestError):
    """Raised when the server encounters an error."""


class UnexpectedError(APIRequestError):
    """Raised when an unexpected error occurs."""


class ConflictError(APIRequestError):
    """Raised when there is a conflict with the current state of the resource."""


def api_error_messages(payload: Any) -> list[str]:
    """Messages of a ShippingBo error body ``{"errors": {"message": [...]}}``.

    Tolerant to variations (string instead of list, other keys under ``errors``).
    """
    if not isinstance(payload, dict):
        return []
    errors = payload.get("errors")
    if isinstance(errors, str):
        return [errors]
    if isinstance(errors, list):
        return [str(e) for e in errors]
    if not isinstance(errors, dict):
        return []
    messages: list[str] = []
    for key, value in errors.items():
        values = value if isinstance(value, list) else [value]
        prefix = "" if key == "message" else f"{key}: "
        messages.extend(f"{prefix}{v}" for v in values)
    return messages
