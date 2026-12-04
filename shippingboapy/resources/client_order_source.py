from __future__ import annotations

from shippingboapy.models.client_order_source import ClientOrderSource, ClientOrderSourceCreate
from shippingboapy.resources.base_resource import Creatable


class ClientOrderSourceResource(Creatable[ClientOrderSourceCreate, ClientOrderSource]):
    _path = "client_order_sources"
    _model = ClientOrderSource
    _create_model = ClientOrderSourceCreate
