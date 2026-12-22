
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CustomerSchema(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str
    phone: str
    preferred_language: str | None = None


class AddressSchema(BaseModel):
    model_config = ConfigDict(extra="allow")

    line1: str
    city: str
    pincode: str


class NDRItemSchema(BaseModel):
    model_config = ConfigDict(extra="allow")

    sku: str
    name: str
    qty: int


class NDRRecordSchema(BaseModel):
    model_config = ConfigDict(extra="allow")

    ndr_id: str
    awb: str
    brand: str
    reason_code: str
    courier_remark: str
    attempt_no: int
    attempted_at: datetime
    payment_mode: str
    cod_amount: int

    customer: CustomerSchema
    address: AddressSchema
    items: list[NDRItemSchema]


class NDRPageSchema(BaseModel):
    model_config = ConfigDict(extra="allow")

    data: list[NDRRecordSchema]
    page: int
    per_page: int
    total: int
    next_page: int | None = None
