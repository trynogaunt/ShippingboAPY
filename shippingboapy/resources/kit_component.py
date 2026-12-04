from __future__ import annotations

from shippingboapy.models.kit_component import KitComponent, KitComponentCreate, KitComponentUpdate
from shippingboapy.resources.base_resource import Creatable, Deletable, Gettable, Updatable


class KitComponentResource(Gettable[KitComponent], Creatable[KitComponentCreate, KitComponent], Updatable[KitComponentUpdate, KitComponent], Deletable):
    _path = "kit_components"
    _model = KitComponent
    _create_model = KitComponentCreate
    _update_model = KitComponentUpdate

    async def get_for_kit(self, kit_id: int | str) -> list[KitComponent]:
        """Components of a kit."""
        return await self._get_many(self._path, params={"kit_product_id": str(kit_id)})
