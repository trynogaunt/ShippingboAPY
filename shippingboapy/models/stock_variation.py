from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from shippingboapy.models.types import ShippingboDateTime


class StockVariationCreate(BaseModel):
    """Body of POST /stock_variations: a relative change of a product's stock.

    Identify the product either by ``product_id``, or by ``product_key`` with the
    matching ``user_ref`` or ``ean13``.
    """
    model_config = ConfigDict(extra="forbid", populate_by_name=True, validate_assignment=True)

    variation: int = Field(..., description="Positive to increment the stock, negative to decrement it.")
    reason: Optional[str] = Field(None, description="Reason of the variation.")
    product_id: Optional[int] = Field(None, description="ShippingBo id of the product.")
    product_key: Optional[Literal["user_ref", "ean13"]] = Field(None, description="Which reference identifies the product.")
    user_ref: Optional[str] = Field(None, description="SKU of the product (with product_key='user_ref').")
    ean13: Optional[str] = Field(None, description="EAN13 of the product (with product_key='ean13').")

    @model_validator(mode="after")
    def _one_way_to_identify_the_product(self) -> "StockVariationCreate":
        if self.product_id is not None:
            if self.product_key is not None:
                raise ValueError("Identify the product by product_id or by product_key, not both.")
            return self
        if self.product_key is None:
            raise ValueError("Identify the product by product_id, or by product_key with user_ref or ean13.")
        if getattr(self, self.product_key) is None:
            raise ValueError(f"product_key='{self.product_key}' requires the {self.product_key} field.")
        return self

    @classmethod
    def by_user_ref(cls, user_ref: str, variation: int, reason: str | None = None) -> "StockVariationCreate":
        return cls(product_key="user_ref", user_ref=user_ref, variation=variation, reason=reason)

    @classmethod
    def by_ean13(cls, ean13: str, variation: int, reason: str | None = None) -> "StockVariationCreate":
        return cls(product_key="ean13", ean13=ean13, variation=variation, reason=reason)


class StockVariation(BaseModel):
    """Result of a stock variation."""
    model_config = ConfigDict(extra="allow", populate_by_name=True, validate_assignment=True)

    id: Optional[int] = None
    product_id: Optional[int] = None
    stock: Optional[int] = Field(None, description="The new stock of the product.")
    created_at: Optional[ShippingboDateTime] = None
    updated_at: Optional[ShippingboDateTime] = None


class BulkStockVariation(BaseModel):
    """One row of POST /stock_variations/perform_variations.

    Identify the product by ``product_id`` or by ``source`` + ``source_ref``; every
    row of a call must use the same way.
    """
    model_config = ConfigDict(extra="forbid", populate_by_name=True, validate_assignment=True)

    variation: int = Field(..., description="Positive to increment the stock, negative to decrement it.")
    reason: Optional[str] = None
    product_id: Optional[int] = None
    source: Optional[str] = Field(None, description="Source of the product (with source_ref).")
    source_ref: Optional[str] = Field(None, description="Source reference of the product (with source).")

    @model_validator(mode="after")
    def _one_way_to_identify_the_product(self) -> "BulkStockVariation":
        by_source = self.source is not None or self.source_ref is not None
        if self.product_id is not None and by_source:
            raise ValueError("Identify the product by product_id or by source/source_ref, not both.")
        if self.product_id is None and (self.source is None or self.source_ref is None):
            raise ValueError("Identify the product by product_id, or by both source and source_ref.")
        return self

    @property
    def identified_by(self) -> str:
        return "product_id" if self.product_id is not None else "source"
