from __future__ import annotations

from shippingboapy.models.reseller import Reseller
from shippingboapy.resources.base_resource import Gettable, Listable


class ResellerResource(Gettable[Reseller], Listable[Reseller]):
    _path = "resellers"
    _model = Reseller
