from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ResellerProductCreate(BaseModel):
    """Body of POST /reseller_products."""
    model_config = ConfigDict(extra="allow", populate_by_name=True, validate_assignment=True)

    reseller_id: int = Field(..., description="The unique identifier of the reseller.")
    product_id: int = Field(..., description="The unique identifier of the product.")
    reseller_ref: str = Field(..., description="The reference of the product at the reseller.")
    active: Optional[bool] = Field(None, description="Indicates whether the reseller product is active.")


class ResellerProductUpdate(BaseModel):
    """Body of PATCH /reseller_products/{id}: only the given fields are sent."""
    model_config = ConfigDict(extra="allow", populate_by_name=True, validate_assignment=True)

    reseller_id: Optional[int] = None
    product_id: Optional[int] = None
    reseller_ref: Optional[str] = None
    active: Optional[bool] = None


class ResellerProduct(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True, validate_assignment=True)

    id: int = Field(..., description="The unique identifier of the reseller product.")
    reseller_id: int = Field(..., description="The unique identifier of the reseller.")
    product_id: int = Field(..., description="The unique identifier of the product.")
    reseller_ref: str = Field(..., description="The reference of the reseller product.")
    active: Optional[bool] = Field(None, description="Indicates whether the reseller product is active.")
    available_stock: Optional[int] = Field(None, description="Available stock computed from the reseller ShippingBo account.")
    physical_stock: Optional[int] = Field(None, description="Physical stock computed on the reseller ShippingBo account.")
