from __future__ import annotations

from shippingboapy.models.address_label_summaries import AddressLabelSummaries
from shippingboapy.resources.base_resource import Listable


class AddressLabelSummariesResource(Listable[AddressLabelSummaries]):
    _path = "address_label_summaries"
    _model = AddressLabelSummaries
