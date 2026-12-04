from __future__ import annotations

from shippingboapy.models.order_dispatch import OrderDispatch
from shippingboapy.resources.base_resource import Gettable


class OrderDispatchResource(Gettable[OrderDispatch]):
    _path = "order_dispatches"
    _model = OrderDispatch
