from datetime import date, timedelta
from unittest.mock import AsyncMock

import httpx
import pytest
from app.services.shipment_service import ShipmentService


@pytest.fixture
def tms_client():
    client = AsyncMock()

    client.post.return_value = httpx.Response(
        200,
        json={"status": "success"},
        request=httpx.Request("POST", "https://example.com"),
    )

    client.get.return_value = httpx.Response(
        200,
        json={
            "pincode": "600001",
            "valid": True,
            "serviceable": True,
        },
        request=httpx.Request("GET", "https://example.com"),
    )

    return client


@pytest.fixture
def service(tms_client):
    fixed_today = date(2026, 12, 24)

    return ShipmentService(
        tms_client,
        today_provider=lambda: fixed_today,
    )


@pytest.mark.anyio
async def test_reattempt_sends_valid_request(service, tms_client):
    delivery_date = service.today_provider() + timedelta(days=1)

    await service.reattempt(
        awb="AWB123",
        delivery_date=delivery_date,
        slot="morning",
        note="Customer requested delivery",
        idempotency_key="reattempt-AWB123",
    )

    tms_client.post.assert_awaited_once_with(
        "/v1/shipments/AWB123/reattempt",
        json={
            "date": delivery_date.isoformat(),
            "slot": "morning",
            "note": "Customer requested delivery",
        },
        idempotency_key="reattempt-AWB123",
    )


@pytest.mark.anyio
async def test_reattempt_rejects_date_beyond_three_days(
    service,
    tms_client,
):
    invalid_date = service.today_provider() + timedelta(days=4)

    with pytest.raises(ValueError, match="three days ahead"):
        await service.reattempt(
            "AWB123",
            invalid_date,
            "morning",
            "Retry",
            "key-1",
        )

    tms_client.post.assert_not_awaited()


@pytest.mark.anyio
async def test_reattempt_rejects_sunday(service, tms_client):
    # Fixed date: Thursday, 24 December 2026.
    # Sunday, 27 December 2026 is three days ahead.
    sunday = date(2026, 12, 27)

    with pytest.raises(ValueError, match="Sunday"):
        await service.reattempt(
            "AWB123",
            sunday,
            "morning",
            "Retry",
            "key-1",
        )

    tms_client.post.assert_not_awaited()


@pytest.mark.anyio
async def test_address_update_sends_valid_request(service, tms_client):
    await service.update_address(
        "AWB123",
        "12 Main Street",
        "Near Bus Stand",
        "Chennai",
        "600001",
        "address-AWB123",
    )

    tms_client.get.assert_awaited_once_with(
        "/v1/pincodes/600001",
    )

    tms_client.post.assert_awaited_once_with(
        "/v1/shipments/AWB123/address",
        json={
            "line1": "12 Main Street",
            "landmark": "Near Bus Stand",
            "city": "Chennai",
            "pincode": "600001",
        },
        idempotency_key="address-AWB123",
    )


@pytest.mark.anyio
async def test_address_update_rejects_invalid_pincode(
    service,
    tms_client,
):
    with pytest.raises(ValueError, match="six digits"):
        await service.update_address(
            "AWB123",
            "12 Main Street",
            "Near Bus Stand",
            "Chennai",
            "1234",
            "address-AWB123",
        )

    tms_client.post.assert_not_awaited()


@pytest.mark.anyio
async def test_payment_mode_change_sends_prepaid_request(
    service,
    tms_client,
):
    await service.change_payment_mode(
        "AWB123",
        "payment-AWB123",
    )

    tms_client.post.assert_awaited_once_with(
        "/v1/shipments/AWB123/payment-mode",
        json={"mode": "prepaid"},
        idempotency_key="payment-AWB123",
    )


@pytest.mark.anyio
async def test_rto_sends_reason(service, tms_client):
    await service.mark_rto(
        "AWB123",
        "Customer declined delivery",
        "rto-AWB123",
    )

    tms_client.post.assert_awaited_once_with(
        "/v1/shipments/AWB123/rto",
        json={"reason": "Customer declined delivery"},
        idempotency_key="rto-AWB123",
    )


@pytest.mark.anyio
async def test_opt_out_sends_empty_payload(service, tms_client):
    await service.opt_out(
        "AWB123",
        "optout-AWB123",
    )

    tms_client.post.assert_awaited_once_with(
        "/v1/shipments/AWB123/opt-out",
        json={},
        idempotency_key="optout-AWB123",
    )


@pytest.mark.anyio
async def test_empty_idempotency_key_is_rejected(
    service,
    tms_client,
):
    with pytest.raises(ValueError, match="Idempotency key"):
        await service.change_payment_mode(
            "AWB123",
            "   ",
        )

    tms_client.post.assert_not_awaited()


@pytest.mark.anyio
async def test_address_update_rejects_non_serviceable_pincode(
    service,
    tms_client,
):
    tms_client.get.return_value = httpx.Response(
        200,
        json={
            "pincode": "631209",
            "valid": True,
            "serviceable": False,
        },
        request=httpx.Request("GET", "https://example.com"),
    )

    with pytest.raises(ValueError, match="not serviceable"):
        await service.update_address(
            "AWB123",
            "12 Main Street",
            "Near Bus Stand",
            "Chennai",
            "631209",
            "address-AWB123",
        )

    tms_client.get.assert_awaited_once_with(
        "/v1/pincodes/631209",
    )
    tms_client.post.assert_not_awaited()


@pytest.mark.anyio
async def test_address_update_rejects_invalid_tms_pincode(
    service,
    tms_client,
):
    tms_client.get.return_value = httpx.Response(
        200,
        json={
            "pincode": "123456",
            "valid": False,
            "serviceable": False,
        },
        request=httpx.Request("GET", "https://example.com"),
    )

    with pytest.raises(ValueError, match="invalid"):
        await service.update_address(
            "AWB123",
            "12 Main Street",
            "Near Bus Stand",
            "Chennai",
            "123456",
            "address-AWB123",
        )

    tms_client.get.assert_awaited_once_with(
        "/v1/pincodes/123456",
    )
    tms_client.post.assert_not_awaited()
