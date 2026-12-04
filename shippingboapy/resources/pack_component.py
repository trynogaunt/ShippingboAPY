from __future__ import annotations

from shippingboapy.models.pack_component import PackComponent, PackComponentCreate
from shippingboapy.resources.base_resource import Creatable, Deletable, Gettable, Updatable


class PackComponentResource(Gettable[PackComponent], Creatable[PackComponentCreate, PackComponent], Updatable[PackComponent, PackComponent], Deletable):
    _path = "pack_components"
    _model = PackComponent
    _create_model = PackComponentCreate
