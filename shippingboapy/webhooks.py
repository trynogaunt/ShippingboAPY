"""Checking and reading the calls ShippingBo makes to a webhook endpoint.

ShippingBo signs each call of an OAuth application: the ``X-Shippingbo-Hmac-SHA256``
header holds base64(HMAC-SHA256(client secret, raw body)). Check it on the raw
bytes of the body, before any JSON parsing::

    from shippingboapy.webhooks import SIGNATURE_HEADER, parse_webhook

    event = parse_webhook(raw_body, request.headers.get(SIGNATURE_HEADER), client_secret)
    if event.object_class == "Order" and not event.deleted:
        order = event.parse_object()

The body is ``{"object_class": ..., "object": {...}, "additional_data": {...}}``.
ShippingBo retries a failed delivery 3 times after about 10 minutes, then 9 times
after about 6 hours: answer quickly with a 2xx and process the event afterwards.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from shippingboapy.exceptions import WebhookSignatureError

SIGNATURE_HEADER = "X-Shippingbo-Hmac-SHA256"


def _as_bytes(value: bytes | bytearray | str) -> bytes:
    return value.encode("utf-8") if isinstance(value, str) else bytes(value)


def compute_signature(body: bytes | str, client_secret: str) -> str:
    """Signature ShippingBo sends for this body: base64(HMAC-SHA256(client_secret, body))."""
    digest = hmac.new(client_secret.encode("utf-8"), _as_bytes(body), hashlib.sha256).digest()
    return base64.b64encode(digest).decode("ascii")


def verify_signature(body: bytes | str, signature: str | None, client_secret: str) -> bool:
    """Whether ``signature`` (the X-Shippingbo-Hmac-SHA256 header) matches the raw body.

    Pass the body exactly as received: re-encoded JSON would not match.
    """
    if not signature or not client_secret:
        return False
    return hmac.compare_digest(compute_signature(body, client_secret).encode("ascii"), signature.strip().encode("ascii", "ignore"))


class WebhookEvent(BaseModel):
    """Body of a webhook call."""
    model_config = ConfigDict(extra="allow")

    object_class: str = Field(..., description="Type of the object, e.g. 'Order'.")
    object: dict[str, Any] = Field(default_factory=dict, description="The object, serialized as by the API.")
    additional_data: Optional[dict[str, Any]] = Field(None, description="Extra data; 'deleted': true on deletion.")

    @property
    def deleted(self) -> bool:
        """Whether the call reports a deletion."""
        return bool((self.additional_data or {}).get("deleted"))

    def parse_object(self) -> Any:
        """The object as a model of the SDK when there is one for its class, else the raw dict."""
        model = _object_models().get(self.object_class)
        return model.model_validate(self.object) if model is not None else self.object


def _object_models() -> dict[str, type[BaseModel]]:
    from shippingboapy.models.order import Order
    from shippingboapy.models.order_event import OrderEvent
    from shippingboapy.models.product import Product
    from shippingboapy.models.product_stock_variation import ProductStockVariation
    from shippingboapy.models.return_order import ReturnOrder
    from shippingboapy.models.shipment import Shipment

    return {
        "Order": Order,
        "OrderEvent": OrderEvent,
        "Product": Product,
        "ProductStockVariation": ProductStockVariation,
        "ReturnOrder": ReturnOrder,
        "Shipment": Shipment,
    }


def parse_webhook(body: bytes | str, signature: str | None, client_secret: str) -> WebhookEvent:
    """Check the signature of a webhook call, then parse its body.

    Raises:
        WebhookSignatureError: The signature is missing or does not match.
        pydantic.ValidationError: The body is not a ShippingBo webhook body.
    """
    if not verify_signature(body, signature, client_secret):
        raise WebhookSignatureError(f"Missing or invalid {SIGNATURE_HEADER} signature.")
    return WebhookEvent.model_validate(json.loads(_as_bytes(body)))
