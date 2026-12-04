from __future__ import annotations

from typing import Literal

from shippingboapy.models.product import Product, ProductCreate, ProductStocksInformations, ProductUpdateId, ProductUpdateKey
from shippingboapy.resources.base_resource import Creatable, Deletable, Gettable, Listable, Updatable


class ProductResource(Gettable[Product], Listable[Product], Creatable[ProductCreate, Product], Updatable[ProductUpdateId, Product], Deletable):
    """Products. ``list()`` also takes ``is_pack=True/False``."""
    _path = "products"
    _model = Product
    _create_model = ProductCreate
    _update_model = ProductUpdateId

    async def get_product_stocks(self, product_id: int | str, product_logistic_unit_id: int | None = None) -> ProductStocksInformations:
        """Stock information of a product (GET /product_stocks/{id})."""
        params = {"product_logistic_unit_id": product_logistic_unit_id} if product_logistic_unit_id is not None else None
        return await self._get_one(f"product_stocks/{product_id}", params=params, model=ProductStocksInformations)

    async def update_by_key(self, key: Literal["user_ref", "ean13"], value: str, physical_stock: int | None = None, stock: int | None = None) -> Product:
        """Update the stock of a product found by SKU (user_ref) or EAN13.

        Args:
            physical_stock: New physical stock; the available stock is recomputed with the orders reserving stock.
            stock: New stock.
        """
        body = ProductUpdateKey(physical_stock=physical_stock, stock=stock)
        return await self._send("PATCH", f"{self._path}/{key}/{value}", body)
