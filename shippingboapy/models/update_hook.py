from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from shippingboapy.models.types import ShippingboDateTime

# Resources a webhook can observe (API reference of /update_hooks and webhook guide).
WebHookObjectClass = Literal[
    "AddressLabelSummary",
    "LabelproviderClientReference",
    "Order",
    "OrderEvent",
    "OrderItemProductMapping",
    "PreOrderReservation",
    "PreparationRun",
    "Product",
    "ProductBarcode",
    "ProductStockVariation",
    "Report",
    "ReturnOrder",
    "Shipment",
    "SlotContent",
    "SlotStockVariation",
    "SupplyCapsule",
    "SupplyCapsuleItem",
    "TrackingInfo",
    "WarehousesTransfer",
]


class WebHookCreate(BaseModel):
    """Body of POST /update_hooks.

    Without ``field`` the hook fires on every creation and update; with ``field="id"``
    only on creation; with another field only when it changes, optionally from
    ``from_value`` and/or to ``to_value``.
    """
    model_config = ConfigDict(extra="allow", populate_by_name=True, validate_assignment=True)

    object_class: WebHookObjectClass = Field(..., description="The resource observed.")
    endpoint_url: str = Field(..., description="The URL ShippingBo calls.")
    activated: Optional[bool] = Field(None, description="Whether the webhook is active.")
    field: Optional[str] = Field(None, description="Only fire when this field changes ('id': only on creation).")
    from_value: Optional[str] = Field(None, description="Only fire when the field changes from this value.")
    to_value: Optional[str] = Field(None, description="Only fire when the field changes to this value.")
    trigger_on_destroy: Optional[bool] = Field(None, description="Also fire on deletion (additional_data.deleted is then true).")


class WebHookUpdate(BaseModel):
    """Body of PATCH /update_hooks/{id}: only the given fields are sent."""
    model_config = ConfigDict(extra="allow", populate_by_name=True, validate_assignment=True)

    object_class: Optional[WebHookObjectClass] = None
    endpoint_url: Optional[str] = None
    activated: Optional[bool] = None
    field: Optional[str] = None
    from_value: Optional[str] = None
    to_value: Optional[str] = None
    trigger_on_destroy: Optional[bool] = None


class WebHook(BaseModel):
    """A webhook (UpdateHook) as returned by the API."""
    model_config = ConfigDict(extra="allow", populate_by_name=True, validate_assignment=True)

    # The reference types it as a string, the API returns an integer.
    id: int | str = Field(..., description="The unique identifier of the webhook.")
    object_class: str = Field(..., description="The class of the object that the webhook is associated with.")
    endpoint_url: str = Field(..., description="The endpoint URL where the webhook will send data.")
    activated: Optional[bool] = Field(None, description="Indicates whether the webhook is activated or not.")
    field: Optional[str] = Field(None, description="The specific field that the webhook is monitoring for changes.")
    from_value: Optional[str] = Field(None, description="The previous value of the monitored field before the change occurred.")
    to_value: Optional[str] = Field(None, description="The new value of the monitored field after the change occurred.")
    trigger_on_destroy: Optional[bool] = Field(None, description="Whether the webhook also fires on deletion.")
    auth_scheme: Optional[str] = Field(None, description="Authentication scheme of the calls.")
    visible: Optional[bool] = Field(None, description="Deprecated: Indicates whether the webhook is visible or not.")
    created_at: Optional[ShippingboDateTime] = None
    updated_at: Optional[ShippingboDateTime] = None
