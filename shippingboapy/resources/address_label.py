from __future__ import annotations

from shippingboapy.models.address_label import AddressLabel
from shippingboapy.resources.base_resource import Downloadable, Gettable


class AddressLabelResource(Gettable[AddressLabel], Downloadable):
    _path = "address_labels"
    _model = AddressLabel
