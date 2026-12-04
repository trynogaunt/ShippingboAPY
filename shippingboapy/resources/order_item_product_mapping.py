from __future__ import annotations

from shippingboapy.models.order_item_product_mapping import OrderItemProductMapping, OrderItemProductMappingCreate
from shippingboapy.resources.base_resource import Creatable, Deletable, Gettable, Listable


class OrderItemProductMappingResource(
    Gettable[OrderItemProductMapping],
    Listable[OrderItemProductMapping],
    Creatable[OrderItemProductMappingCreate, OrderItemProductMapping],
    Deletable,
):
    _path = "order_item_product_mappings"
    _model = OrderItemProductMapping
    _create_model = OrderItemProductMappingCreate
