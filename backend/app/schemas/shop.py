from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ProductKind = Literal["ticket", "coupon", "sticker"]


class ProductOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    kind: ProductKind
    price: int


class PurchaseIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    product_id: str = Field(alias="productId", min_length=1, max_length=64)
    #: Client-generated; resending the same id returns the original purchase without charging again.
    request_id: UUID = Field(alias="requestId")


class PurchaseOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True)

    id: int
    product_id: str = Field(alias="productId")
    product_name: str = Field(alias="productName")
    kind: ProductKind | None = None
    price: int
    created_at: datetime = Field(alias="createdAt")


class PurchaseResultOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    purchase: PurchaseOut
    balance: int


class PurchasePage(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    items: list[PurchaseOut]
    total: int
