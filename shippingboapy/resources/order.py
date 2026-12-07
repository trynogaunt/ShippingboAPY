from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from shippingboapy.models.order import (
    Order,
    OrderCreate,
    OrderItemCreate,
    OrderItemUpdate,
    OrderListItem,
    OrderUpdate,
    Suborder,
    SuborderSplit,
)
from shippingboapy.resources.base_resource import Creatable, Gettable, Listable, Updatable


class OrderResource(Gettable[Order], Listable[OrderListItem], Creatable[OrderCreate, Order], Updatable[OrderUpdate, Order]):
    """Orders. ``list()`` returns OrderSummary items, or ArchivedOrder for archived ones.

    Searchable fields (API reference): created_at, shipped_at, origin_created_at (gt, lt),
    source, source_ref, origin_ref, state (eq); sort e.g. [("created_at", "desc")].
    """
    _path = "orders"
    _model = Order
    _list_model = OrderListItem
    _create_model = OrderCreate
    _update_model = OrderUpdate

    async def recompute(self, order_id: int | str) -> Order:
        """Recompute the mapped products of an order."""
        return await self._send("POST", f"{self._path}/{order_id}/recompute_mapped_products")

    async def remove_from_run(self, order_id: int | str) -> Order:
        """Remove an order from its preparation run."""
        return await self._send("POST", f"{self._path}/{order_id}/remove_from_run")

    async def redispatch(self, order_id: int | str) -> None:
        """Retry the dispatch of an order."""
        await self._send("POST", f"{self._path}/{order_id}/retry_order_dispatch", model=False)

    async def split(self, order_id: int | str, suborder: SuborderSplit | Mapping[str, Any]) -> None:
        """Split a suborder out of an order."""
        await self._send("POST", f"{self._path}/{order_id}/split_suborder", suborder, body_model=SuborderSplit, model=False)

    async def get_suborders(self, order_id: int | str) -> list[Suborder]:
        """States and quantities of the suborders of an order."""
        return await self._get_many(f"{self._path}/{order_id}/suborders", model=Suborder)

    async def update_order_items(self, order_id: int | str, order_items: list[OrderItemUpdate | Mapping[str, Any]]) -> Order:
        """Update items of an order (POST /orders/{id}/update_order_items, each item with its id)."""
        items = [
            (OrderItemUpdate.model_validate(dict(item)) if isinstance(item, Mapping) else item)
            .model_dump(by_alias=True, exclude_none=True, mode="json")
            for item in order_items
        ]
        return await self._send("POST", f"{self._path}/{order_id}/update_order_items", {"order_items": items})

    async def add_order_item(self, order_id: int | str, order_item: OrderItemCreate | OrderItemUpdate | Mapping[str, Any]) -> Order:
        """Add an item to an order (POST /orders/{id}/order_items). A new item has no id yet."""
        return await self._send("POST", f"{self._path}/{order_id}/order_items", order_item, body_model=OrderItemCreate)
