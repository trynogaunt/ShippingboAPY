from __future__ import annotations

from shippingboapy.models.shipment import Shipment, ShipmentCreate
from shippingboapy.resources.base_resource import Creatable


class ShipmentResource(Creatable[ShipmentCreate, Shipment]):
    _path = "shipments"
    _model = Shipment
    _create_model = ShipmentCreate
