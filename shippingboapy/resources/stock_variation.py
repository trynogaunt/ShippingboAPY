from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from shippingboapy.models.stock_variation import BulkStockVariation, StockVariation, StockVariationCreate
from shippingboapy.resources.base_resource import Creatable


class StockVariationResource(Creatable[StockVariationCreate, StockVariation]):
    """Relative stock changes (POST /stock_variations).

    A variation is added to the current stock: it is never replayed after a 5xx or a
    network error, since the first attempt may have been applied. To set an absolute
    stock, use ``products.update_by_key(..., stock=...)`` instead.
    """
    _path = "stock_variations"
    _model = StockVariation
    _create_model = StockVariationCreate

    async def perform_variations(self, variations: Sequence[BulkStockVariation | Mapping[str, Any]]) -> int:
        """Apply several variations in one asynchronous job.

        Every row must identify its product the same way (product_id, or source +
        source_ref).

        Returns:
            int: The upload_id of the job.
        """
        rows = [v if isinstance(v, BulkStockVariation) else BulkStockVariation.model_validate(dict(v)) for v in variations]
        if not rows:
            raise ValueError("No stock variation to perform.")
        ways = {row.identified_by for row in rows}
        if len(ways) > 1:
            raise ValueError("Every row must identify its product the same way (product_id, or source and source_ref).")
        body = {"stock_variations": [row.model_dump(exclude_none=True, mode="json") for row in rows]}
        response = await self.client._request("POST", f"{self._path}/perform_variations", json=body)
        return int(self._unwrap(response)["upload_id"])
