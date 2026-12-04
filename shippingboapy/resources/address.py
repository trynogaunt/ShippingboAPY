from __future__ import annotations

from shippingboapy.models.address import Address, AddressCreate, AddressUpdate
from shippingboapy.resources.base_resource import Creatable, Deletable, Gettable, Listable, Updatable


class AddressResource(Gettable[Address], Listable[Address], Creatable[AddressCreate, Address], Updatable[AddressUpdate, Address], Deletable):
    _path = "addresses"
    _model = Address
    _create_model = AddressCreate
    _update_model = AddressUpdate
