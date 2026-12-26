import httpx
import pytest
from app.integrations.tms_client import TMSClient
from app.services.shipment_service import ShipmentService
from pydantic import ValidationError


def create_test_service(response_data):
    requests = []

    def handler(request):
        requests.append(request)

        return httpx.Response(
            200,
            json=response_data,
        )

    transport = httpx.MockTransport(handler)
    client = TMSClient(transport=transport)

    return ShipmentService(client), client, requests


@pytest.fixture
def shipment_payload():
    return {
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


@pytest.mark.anyio
async def test_get_shipment_returns_validated_shipment(shipment_payload):
    service, client, _requests = create_test_service(shipment_payload)

    try:
        shipment = await service.get_shipment("DLVS41149B6E")

        assert shipment.awb == "DLVS41149B6E"
        assert shipment.status == "NDR"
        assert shipment.payment_mode == "COD"
        assert shipment.opted_out is False
        assert len(shipment.timeline) == 1
    finally:
        await client.close()


@pytest.mark.anyio
async def test_get_shipment_uses_correct_awb_endpoint(shipment_payload):
    service, client, requests = create_test_service(shipment_payload)

    try:
        await service.get_shipment("DLVS41149B6E")

        assert len(requests) == 1
        assert requests[0].method == "GET"
        assert requests[0].url.path == "/v1/shipments/DLVS41149B6E"
    finally:
        await client.close()


@pytest.mark.anyio
async def test_get_shipment_rejects_empty_awb(shipment_payload):
    service, client, requests = create_test_service(shipment_payload)

    try:
        with pytest.raises(ValueError, match="AWB cannot be empty"):
            await service.get_shipment(" ")

        assert requests == []
    finally:
        await client.close()


@pytest.mark.anyio
async def test_get_shipment_rejects_invalid_tms_response():
    invalid_payload = {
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

    service, client, requests = create_test_service(invalid_payload)

    try:
        with pytest.raises(ValidationError):
            await service.get_shipment("DLVS41149B6E")

        assert len(requests) == 1
    finally:
        await client.close()


@pytest.mark.anyio
async def test_get_pincode_returns_serviceable_result():
    payload = {
        "pincode": "600001",
        "valid": True,
        "serviceable": True,
    }

    service, client, _requests = create_test_service(payload)

    try:
        result = await service.get_pincode("600001")

        assert result.pincode == "600001"
        assert result.valid is True
        assert result.serviceable is True
    finally:
        await client.close()


@pytest.mark.anyio
async def test_get_pincode_returns_non_serviceable_result():
    payload = {
        "pincode": "631209",
        "valid": True,
        "serviceable": False,
    }

    service, client, _requests = create_test_service(payload)

    try:
        result = await service.get_pincode("631209")

        assert result.pincode == "631209"
        assert result.valid is True
        assert result.serviceable is False
    finally:
        await client.close()


@pytest.mark.anyio
async def test_get_pincode_uses_correct_endpoint():
    payload = {
        "pincode": "600001",
        "valid": True,
        "serviceable": True,
    }

    service, client, requests = create_test_service(payload)

    try:
        await service.get_pincode("600001")

        assert len(requests) == 1
        assert requests[0].method == "GET"
        assert requests[0].url.path == "/v1/pincodes/600001"
    finally:
        await client.close()


@pytest.mark.anyio
async def test_get_pincode_rejects_invalid_format():
    payload = {
        "pincode": "600001",
        "valid": True,
        "serviceable": True,
    }

    service, client, requests = create_test_service(payload)

    try:
        with pytest.raises(
            ValueError,
            match="Pincode must contain exactly six digits",
        ):
            await service.get_pincode("1234")

        assert requests == []
    finally:
        await client.close()


@pytest.mark.anyio
async def test_get_pincode_rejects_malformed_tms_response():
    invalid_payload = {
        "pincode": "600001",
        "valid": "yes",
        "serviceable": True,
    }

    service, client, requests = create_test_service(invalid_payload)

    try:
        with pytest.raises(ValidationError):
            await service.get_pincode("600001")

        assert len(requests) == 1
    finally:
        await client.close()
