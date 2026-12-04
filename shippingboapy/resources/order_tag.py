from __future__ import annotations

from shippingboapy.models.order_tag import OrderTag, OrderTagCreate
from shippingboapy.resources.base_resource import Creatable, Deletable, Gettable


class OrderTagResource(Gettable[OrderTag], Creatable[OrderTagCreate, OrderTag], Deletable):
    _path = "order_tags"
    _model = OrderTag
    _create_model = OrderTagCreate
