"""Every resource class must be reachable from the Client."""
import pytest


@pytest.mark.parametrize(
    "attribute",
    ["return_orders", "shipments", "shipping_methods", "package_picture_configs"],
)
async def test_resource_is_attached(client, attribute):
    assert hasattr(client, attribute)
