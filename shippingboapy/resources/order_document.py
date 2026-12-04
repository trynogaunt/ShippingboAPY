from __future__ import annotations

from shippingboapy.models.order_document import OrderDocument, OrderDocumentCreate
from shippingboapy.resources.base_resource import Creatable, Downloadable, Gettable


class OrderDocumentResource(Gettable[OrderDocument], Creatable[OrderDocumentCreate, OrderDocument], Downloadable):
    _path = "order_documents"
    _model = OrderDocument
    _create_model = OrderDocumentCreate
