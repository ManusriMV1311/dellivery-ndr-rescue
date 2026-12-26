from datetime import date
from unittest.mock import AsyncMock

import pytest
from app.agents.tms_action_executor import TMSActionExecutor
from app.models.conversation import (
    ConversationState,
    NDRReasonCode,
    ResolutionAction,
)
from app.schemas.conversation import ConversationSchema


@pytest.fixture
def shipment_service():
    service = AsyncMock()
    return service


@pytest.fixture
def executor(shipment_service):
    return TMSActionExecutor(
        shipment_service=shipment_service,
        today_provider=lambda: date(2026, 12, 24),
    )


def make_conversation(
    action: ResolutionAction,
    reason_code: NDRReasonCode,
    details: dict[str, str],
) -> ConversationSchema:
    return ConversationSchema(
        conversation_id="test-conversation-001",
        awb="DLVS41149B6E",
        reason_code=reason_code,
        state=ConversationState.ACTION_PENDING,
        action=action,
        customer_confirmed=True,
        customer_opted_out=False,
        collected_details=details,
    )


@pytest.mark.anyio
async def test_executes_reattempt(executor, shipment_service):
    conversation = make_conversation(
        ResolutionAction.REATTEMPT,
        NDRReasonCode.FUTURE_DELIVERY_REQUESTED,
        {
            "delivery_date": "2026-12-25",
            "delivery_slot": "afternoon",
        },
    )

    updated = await executor.execute(conversation)

    shipment_service.reattempt.assert_awaited_once_with(
        awb="DLVS41149B6E",
        delivery_date=date(2026, 12, 25),
        slot="afternoon",
        note=(
            "Customer confirmed delivery reattempt. "
            "NDR reason: FUTURE_DELIVERY_REQUESTED"
        ),
        idempotency_key=("ndr-rescue:test-conversation-001:reattempt"),
    )

    assert updated.state == ConversationState.RESOLVED


@pytest.mark.anyio
async def test_executes_address_update(executor, shipment_service):
    conversation = make_conversation(
        ResolutionAction.UPDATE_ADDRESS,
        NDRReasonCode.ADDRESS_ISSUE,
        {
            "line1": "12 Main Street",
            "landmark": "Near Bus Stand",
            "city": "Chennai",
            "pincode": "600001",
        },
    )

    updated = await executor.execute(conversation)

    shipment_service.update_address.assert_awaited_once_with(
        awb="DLVS41149B6E",
        line1="12 Main Street",
        landmark="Near Bus Stand",
        city="Chennai",
        pincode="600001",
        idempotency_key=("ndr-rescue:test-conversation-001:update_address"),
    )

    assert updated.state == ConversationState.RESOLVED


@pytest.mark.anyio
async def test_executes_payment_mode_change(
    executor,
    shipment_service,
):
    conversation = make_conversation(
        ResolutionAction.CHANGE_PAYMENT_MODE,
        NDRReasonCode.COD_NOT_READY,
        {"payment_readiness": "prefers_prepaid"},
    )

    updated = await executor.execute(conversation)

    shipment_service.change_payment_mode.assert_awaited_once_with(
        awb="DLVS41149B6E",
        idempotency_key=("ndr-rescue:test-conversation-001:change_payment_mode"),
    )

    assert updated.state == ConversationState.RESOLVED


@pytest.mark.anyio
async def test_executes_rto(executor, shipment_service):
    conversation = make_conversation(
        ResolutionAction.MARK_RTO,
        NDRReasonCode.CUSTOMER_REFUSED,
        {
            "refusal_reason": "Customer does not want delivery",
            "delivery_intent": "refuses_delivery",
        },
    )

    updated = await executor.execute(conversation)

    shipment_service.mark_rto.assert_awaited_once_with(
        awb="DLVS41149B6E",
        reason="Customer does not want delivery",
        idempotency_key=("ndr-rescue:test-conversation-001:mark_rto"),
    )

    assert updated.state == ConversationState.RESOLVED


@pytest.mark.anyio
async def test_unreachable_customer_uses_default_reattempt_date(
    executor,
    shipment_service,
):
    conversation = make_conversation(
        ResolutionAction.REATTEMPT,
        NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        {
            "availability": "available",
            "delivery_slot": "morning",
        },
    )

    await executor.execute(conversation)

    shipment_service.reattempt.assert_awaited_once_with(
        awb="DLVS41149B6E",
        delivery_date=date(2026, 12, 24),
        slot="morning",
        note=(
            "Customer confirmed delivery reattempt. NDR reason: CUSTOMER_NOT_REACHABLE"
        ),
        idempotency_key=("ndr-rescue:test-conversation-001:reattempt"),
    )


@pytest.mark.anyio
async def test_default_reattempt_date_skips_sunday(
    shipment_service,
):
    executor = TMSActionExecutor(
        shipment_service=shipment_service,
        today_provider=lambda: date(2026, 12, 27),
    )

    conversation = make_conversation(
        ResolutionAction.REATTEMPT,
        NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        {
            "availability": "available",
            "delivery_slot": "morning",
        },
    )

    await executor.execute(conversation)

    shipment_service.reattempt.assert_awaited_once()

    call = shipment_service.reattempt.await_args

    assert call.kwargs["delivery_date"] == date(2026, 12, 28)


@pytest.mark.anyio
async def test_rejects_conversation_not_pending(
    executor,
    shipment_service,
):
    conversation = make_conversation(
        ResolutionAction.REATTEMPT,
        NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        {"delivery_slot": "morning"},
    ).model_copy(update={"state": ConversationState.COLLECTING_DETAILS})

    with pytest.raises(ValueError, match="ACTION_PENDING"):
        await executor.execute(conversation)

    shipment_service.reattempt.assert_not_awaited()


@pytest.mark.anyio
async def test_rejects_unconfirmed_customer(
    executor,
    shipment_service,
):
    conversation = make_conversation(
        ResolutionAction.REATTEMPT,
        NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        {"delivery_slot": "morning"},
    ).model_copy(update={"customer_confirmed": False})

    with pytest.raises(ValueError, match="confirmation"):
        await executor.execute(conversation)

    shipment_service.reattempt.assert_not_awaited()


@pytest.mark.anyio
async def test_rejects_opted_out_customer(
    executor,
    shipment_service,
):
    conversation = make_conversation(
        ResolutionAction.REATTEMPT,
        NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        {"delivery_slot": "morning"},
    ).model_copy(update={"customer_opted_out": True})

    with pytest.raises(ValueError, match="(?i)opted-out"):
        await executor.execute(conversation)

    shipment_service.reattempt.assert_not_awaited()


@pytest.mark.anyio
async def test_tms_failure_does_not_resolve_conversation(
    executor,
    shipment_service,
):
    shipment_service.reattempt.side_effect = TimeoutError("TMS response timed out")

    conversation = make_conversation(
        ResolutionAction.REATTEMPT,
        NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        {"delivery_slot": "morning"},
    )

    with pytest.raises(TimeoutError):
        await executor.execute(conversation)

    shipment_service.reattempt.assert_awaited_once()

    assert conversation.state == ConversationState.ACTION_PENDING
    assert conversation.customer_confirmed is True


@pytest.mark.anyio
async def test_unreachable_customer_uses_persisted_proposed_date(
    executor,
    shipment_service,
):
    conversation = make_conversation(
        ResolutionAction.REATTEMPT,
        NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        {
            "availability": "available",
            "delivery_date": "2026-12-26",
            "delivery_slot": "evening",
        },
    )

    await executor.execute(conversation)

    call = shipment_service.reattempt.await_args

    assert call.kwargs["delivery_date"] == date(2026, 12, 26)
    assert call.kwargs["slot"] == "evening"
