from __future__ import annotations

from shippingboapy.models.carrier import Carrier
from shippingboapy.resources.base_resource import Listable


class CarrierResource(Listable[Carrier]):
    """Carriers. Searchable on name (eq, contains)."""
    _path = "carriers"
    _model = Carrier
