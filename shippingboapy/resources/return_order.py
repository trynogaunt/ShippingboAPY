from __future__ import annotations

from shippingboapy.models.return_order import ReturnOrder
from shippingboapy.resources.base_resource import Gettable, Listable


class ReturnOrderResource(Gettable[ReturnOrder], Listable[ReturnOrder]):
    _path = "return_orders"
    _model = ReturnOrder
