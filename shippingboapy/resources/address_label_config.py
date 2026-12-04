from __future__ import annotations

from shippingboapy.models.address_label_config import AddressLabelConfig, AddressLabelConfigDetails
from shippingboapy.resources.base_resource import Gettable, Listable


class AddressLabelConfigResource(Gettable[AddressLabelConfigDetails], Listable[AddressLabelConfig]):
    _path = "address_label_configs"
    _model = AddressLabelConfigDetails
    _list_model = AddressLabelConfig
