from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Literal
from urllib.parse import quote
from zoneinfo import ZoneInfo

import httpx

from app.integrations.tms_client import TMSClient
from app.schemas.pincode import PincodeSchema
from app.schemas.shipment import ShipmentSchema

IST = ZoneInfo("Asia/Kolkata")

DeliverySlot = Literal["morning", "afternoon", "evening"]


class ShipmentService:
    """Validates shipment operations and delegates writes to the TMS."""

    def __init__(
        self,
        tms_client: TMSClient,
        today_provider: Callable[[], date] | None = None,
    ) -> None:
        self.tms_client = tms_client
        self.today_provider = today_provider or (lambda: datetime.now(IST).date())

    @staticmethod
    def _validate_awb(awb: str) -> str:
        awb = awb.strip()
        if not awb:
            raise ValueError("AWB cannot be empty")
        return quote(awb, safe="")

    @staticmethod
    def _validate_idempotency_key(key: str) -> str:
        key = key.strip()
        if not key:
            raise ValueError("Idempotency key cannot be empty")
        return key

    async def get_shipment(self, awb: str) -> ShipmentSchema:
        """Retrieve and validate shipment details from the TMS."""

        shipment_awb = self._validate_awb(awb)

        response = await self.tms_client.get(f"/v1/shipments/{shipment_awb}")

        return ShipmentSchema.model_validate(response.json())

    async def get_pincode(self, pincode: str) -> PincodeSchema:
        """Retrieve and validate delivery serviceability information."""

        pincode = pincode.strip()

        if not pincode.isdigit() or len(pincode) != 6:
            raise ValueError("Pincode must contain exactly six digits")

        response = await self.tms_client.get(f"/v1/pincodes/{pincode}")

        return PincodeSchema.model_validate(response.json())

    async def reattempt(
        self,
        awb: str,
        delivery_date: date,
        slot: DeliverySlot,
        note: str,
        idempotency_key: str,
    ) -> httpx.Response:
        """Schedule a valid delivery reattempt."""

        today = self.today_provider()
        latest_date = today + timedelta(days=3)

        if not today <= delivery_date <= latest_date:
            raise ValueError(
                "Reattempt date must be between today and three days ahead"
            )

        if delivery_date.weekday() == 6:
            raise ValueError("Reattempts cannot be scheduled on Sunday")

        if slot not in ("morning", "afternoon", "evening"):
            raise ValueError("Invalid delivery slot")

        if not note.strip():
            raise ValueError("Reattempt note cannot be empty")

        shipment_awb = self._validate_awb(awb)
        key = self._validate_idempotency_key(idempotency_key)

        return await self.tms_client.post(
            f"/v1/shipments/{shipment_awb}/reattempt",
            json={
                "date": delivery_date.isoformat(),
                "slot": slot,
                "note": note.strip(),
            },
            idempotency_key=key,
        )

    async def update_address(
        self,
        awb: str,
        line1: str,
        landmark: str,
        city: str,
        pincode: str,
        idempotency_key: str,
    ) -> httpx.Response:
        """Submit a corrected delivery address."""

        fields = {
            "line1": line1,
            "landmark": landmark,
            "city": city,
            "pincode": pincode,
        }

        for field, value in fields.items():
            if not value.strip():
                raise ValueError(f"{field} cannot be empty")

        if not pincode.isdigit() or len(pincode) != 6:
            raise ValueError("Pincode must contain exactly six digits")

        pincode_result = await self.get_pincode(pincode)

        if not pincode_result.valid:
            raise ValueError("The provided pincode is invalid")

        if not pincode_result.serviceable:
            raise ValueError("The provided pincode is not serviceable")

        shipment_awb = self._validate_awb(awb)
        key = self._validate_idempotency_key(idempotency_key)

        return await self.tms_client.post(
            f"/v1/shipments/{shipment_awb}/address",
            json={field: value.strip() for field, value in fields.items()},
            idempotency_key=key,
        )

    async def change_payment_mode(
        self,
        awb: str,
        idempotency_key: str,
    ) -> httpx.Response:
        """Request conversion from COD to prepaid."""

        shipment_awb = self._validate_awb(awb)
        key = self._validate_idempotency_key(idempotency_key)

        return await self.tms_client.post(
            f"/v1/shipments/{shipment_awb}/payment-mode",
            json={"mode": "prepaid"},
            idempotency_key=key,
        )

    async def mark_rto(
        self,
        awb: str,
        reason: str,
        idempotency_key: str,
    ) -> httpx.Response:
        """Request return-to-origin for a shipment."""

        if not reason.strip():
            raise ValueError("RTO reason cannot be empty")

        shipment_awb = self._validate_awb(awb)
        key = self._validate_idempotency_key(idempotency_key)

        return await self.tms_client.post(
            f"/v1/shipments/{shipment_awb}/rto",
            json={"reason": reason.strip()},
            idempotency_key=key,
        )

    async def opt_out(
        self,
        awb: str,
        idempotency_key: str,
    ) -> httpx.Response:
        """Submit a customer's opt-out request."""

        shipment_awb = self._validate_awb(awb)
        key = self._validate_idempotency_key(idempotency_key)

        return await self.tms_client.post(
            f"/v1/shipments/{shipment_awb}/opt-out",
            json={},
            idempotency_key=key,
        )
