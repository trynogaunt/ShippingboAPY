from __future__ import annotations

from shippingboapy.models.shipping_method import ShippingMethod
from shippingboapy.resources.base_resource import Listable


class ShippingMethodResource(Listable[ShippingMethod]):
    _path = "shipping_methods"
    _model = ShippingMethod
