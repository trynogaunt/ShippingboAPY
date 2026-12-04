from __future__ import annotations

from shippingboapy.models.filter import ProductVariationStockFilter
from shippingboapy.models.product_stock_variation import ProductStockVariation
from shippingboapy.resources.base_resource import Listable


class ProductStockVariationResource(Listable[ProductStockVariation]):
    """Stock variations of products.

    Searchable on product_id, created_at, reason, and on the product title, user_ref
    and ean13 (joined automatically).
    """
    _path = "product_stock_variations"
    _model = ProductStockVariation
    _filter_class = ProductVariationStockFilter
