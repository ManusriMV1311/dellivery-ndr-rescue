
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ShipmentTimelineEventSchema(BaseModel):
    model_config = ConfigDict(extra="allow")

    at: datetime
    event: str
    detail: str


class ShipmentSchema(BaseModel):
    model_config = ConfigDict(extra="allow")

    awb: str
    brand: str
    status: str
    payment_mode: str
    cod_amount: int
    address: dict[str, object] | str
    next_attempt: dict[str, object] | str | None
    opted_out: bool
    timeline: list[ShipmentTimelineEventSchema]
