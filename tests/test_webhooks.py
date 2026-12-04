import base64
import hashlib
import hmac
import json

import pytest

from shippingboapy import SIGNATURE_HEADER, WebhookSignatureError, compute_signature, parse_webhook, verify_signature
from shippingboapy.models.order import Order

SECRET = "my_client_secret"
BODY = json.dumps({
    "object_class": "Order",
    "object": {"id": 980191553, "state": "to_be_prepared", "created_at": "2023-08-31T08:53:17+00:00"},
    "additional_data": {},
}).encode()


def reference_signature(body: bytes, secret: str) -> str:
    """Python example of the ShippingBo documentation."""
    return base64.b64encode(hmac.new(secret.encode("utf-8"), body, digestmod=hashlib.sha256).digest()).decode()


def test_header_name():
    assert SIGNATURE_HEADER == "X-Shippingbo-Hmac-SHA256"


def test_signature_matches_the_documentation():
    assert compute_signature(BODY, SECRET) == reference_signature(BODY, SECRET)


def test_verify_signature():
    signature = reference_signature(BODY, SECRET)

    assert verify_signature(BODY, signature, SECRET)
    assert verify_signature(BODY.decode(), signature, SECRET)
    assert verify_signature(BODY, f" {signature}\n", SECRET)


@pytest.mark.parametrize(
    ("body", "signature", "secret"),
    [
        (BODY, None, SECRET),
        (BODY, "", SECRET),
        (BODY, reference_signature(BODY, "other secret"), SECRET),
        (BODY + b" ", reference_signature(BODY, SECRET), SECRET),
        (BODY, reference_signature(BODY, SECRET), ""),
        (BODY, "not base64 é", SECRET),
    ],
    ids=["missing", "empty", "other-secret", "tampered-body", "no-secret", "garbage"],
)
def test_verify_signature_rejects(body, signature, secret):
    assert not verify_signature(body, signature, secret)


def test_parse_webhook():
    event = parse_webhook(BODY, reference_signature(BODY, SECRET), SECRET)

    assert event.object_class == "Order"
    assert not event.deleted
    order = event.parse_object()
    assert isinstance(order, Order)
    assert order.id == 980191553


def test_parse_webhook_deletion_and_unknown_class():
    raw = json.dumps({"object_class": "TrackingInfo", "object": {"id": 1}, "additional_data": {"deleted": True}, "update_hook_id": 5}).encode()

    event = parse_webhook(raw, compute_signature(raw, SECRET), SECRET)

    assert event.deleted
    assert event.parse_object() == {"id": 1}
    assert event.model_extra == {"update_hook_id": 5}


def test_parse_webhook_rejects_a_bad_signature():
    with pytest.raises(WebhookSignatureError):
        parse_webhook(BODY, "bad", SECRET)
