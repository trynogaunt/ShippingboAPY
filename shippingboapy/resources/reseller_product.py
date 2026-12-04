from __future__ import annotations

from shippingboapy.models.reseller_product import ResellerProduct, ResellerProductCreate, ResellerProductUpdate
from shippingboapy.resources.base_resource import Creatable, Gettable, Listable, Updatable


class ResellerProductResource(Gettable[ResellerProduct], Listable[ResellerProduct], Creatable[ResellerProductCreate, ResellerProduct], Updatable[ResellerProductUpdate, ResellerProduct]):
    """Reseller products. ``list()`` requires a product_id filter."""
    _path = "reseller_products"
    _model = ResellerProduct
    _create_model = ResellerProductCreate
    _update_model = ResellerProductUpdate
    _mandatory_filters = ("product_id",)
