from __future__ import annotations

from shippingboapy.models.dangerous_good_product_information import (
    DangerousGoodProductInformation,
    DangerousGoodProductInformationCreate,
    DangerousGoodProductInformationUpdate,
)
from shippingboapy.resources.base_resource import Creatable, Deletable, Gettable, Listable, Updatable


class DangerousGoodProductInformationResource(
    Gettable[DangerousGoodProductInformation],
    Listable[DangerousGoodProductInformation],
    Creatable[DangerousGoodProductInformationCreate, DangerousGoodProductInformation],
    Updatable[DangerousGoodProductInformationUpdate, DangerousGoodProductInformation],
    Deletable,
):
    _path = "dangerous_goods_product_informations"
    _model = DangerousGoodProductInformation
    _create_model = DangerousGoodProductInformationCreate
    _update_model = DangerousGoodProductInformationUpdate
