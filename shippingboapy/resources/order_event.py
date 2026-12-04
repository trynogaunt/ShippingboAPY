from __future__ import annotations

from shippingboapy.models.order_event import OrderEvent, OrderEventCreate
from shippingboapy.resources.base_resource import Creatable, Gettable


class OrderEventResource(Gettable[OrderEvent], Creatable[OrderEventCreate, OrderEvent]):
    _path = "order_events"
    _model = OrderEvent
    _create_model = OrderEventCreate
