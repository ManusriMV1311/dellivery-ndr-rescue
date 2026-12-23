
from datetime import UTC, datetime

from app.schemas.shipment import (
    ShipmentSchema,
    ShipmentTimelineEventSchema,
)
from pydantic import ValidationError


def test_shipment_schema_accepts_observed_tms_response():
    payload = {
        "awb": "DLVS41149B6E",
        "brand": "Wakefit",
        "status": "NDR",
        "payment_mode": "COD",
        "cod_amount": 399,
        "address": {
            "city": "Test City",
            "pincode": "600001",
        },
        "next_attempt": None,
        "opted_out": False,
        "timeline": [
            {
                "at": "2026-12-23T05:27:48.412Z",
                "event": "DELIVERY_FAILED",
                "detail": "CUSTOMER_NOT_REACHABLE",
            }
        ],
    }

    shipment = ShipmentSchema.model_validate(payload)

    assert shipment.awb == "DLVS41149B6E"
    assert shipment.status == "NDR"
    assert shipment.next_attempt is None
    assert shipment.opted_out is False
    assert len(shipment.timeline) == 1
    assert shipment.timeline[0].event == "DELIVERY_FAILED"


def test_shipment_schema_accepts_string_address():
    payload = {
        "awb": "DLVS41149B6E",
        "brand": "Wakefit",
        "status": "NDR",
        "payment_mode": "COD",
        "cod_amount": 399,
        "address": "Test address",
        "next_attempt": None,
        "opted_out": False,
        "timeline": [],
    }

    shipment = ShipmentSchema.model_validate(payload)

    assert shipment.address == "Test address"


def test_shipment_timeline_event_parses_timestamp():
    event = ShipmentTimelineEventSchema.model_validate(
        {
            "at": "2026-12-23T05:27:48.412Z",
            "event": "DELIVERY_FAILED",
            "detail": "CUSTOMER_NOT_REACHABLE",
        }
    )

    assert isinstance(event.at, datetime)
    assert event.at.tzinfo == UTC


def test_shipment_schema_rejects_invalid_opt_out_type():
    payload = {
        "awb": "DLVS41149B6E",
        "brand": "Wakefit",
        "status": "NDR",
        "payment_mode": "COD",
        "cod_amount": 399,
        "address": {},
        "next_attempt": None,
        "opted_out": "not-a-boolean",
        "timeline": [],
    }

    try:
        ShipmentSchema.model_validate(payload)
    except ValidationError:
        pass
    else:
        raise AssertionError("Invalid opt-out value was accepted")
