from datetime import date

import pytest
from app.agents.ndr_workflow_engine import NDRWorkflowEngine
from app.models.conversation import (
    NDRReasonCode,
    ResolutionAction,
)
from app.schemas.conversation import ConversationSchema


@pytest.fixture
def engine():
    return NDRWorkflowEngine(today_provider=lambda: date(2026, 12, 24))


@pytest.mark.parametrize(
    ("reason_code", "required_details", "expected_action"),
    [
        (
            NDRReasonCode.CUSTOMER_NOT_REACHABLE,
            {
                "availability": "available",
                "delivery_slot": "morning",
            },
            ResolutionAction.REATTEMPT,
        ),
        (
            NDRReasonCode.ADDRESS_ISSUE,
            {
                "line1": "12 Main Street",
                "landmark": "Near Bus Stand",
                "city": "Chennai",
                "pincode": "600001",
            },
            ResolutionAction.UPDATE_ADDRESS,
        ),
        (
            NDRReasonCode.FUTURE_DELIVERY_REQUESTED,
            {
                "delivery_date": "2026-12-25",
                "delivery_slot": "afternoon",
            },
            ResolutionAction.REATTEMPT,
        ),
        (
            NDRReasonCode.CUSTOMER_REFUSED,
            {
                "refusal_reason": "Customer unavailable",
                "delivery_intent": "wants_delivery",
                "delivery_date": "2026-12-25",
                "delivery_slot": "afternoon",
            },
            ResolutionAction.REATTEMPT,
        ),
        (
            NDRReasonCode.COD_NOT_READY,
            {"payment_readiness": "prefers_prepaid"},
            ResolutionAction.CHANGE_PAYMENT_MODE,
        ),
    ],
)
def test_workflow_is_ready_when_required_details_are_present(
    engine,
    reason_code,
    required_details,
    expected_action,
):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=reason_code,
        collected_details=required_details,
    )

    result = engine.evaluate(conversation)

    assert result.ready_for_resolution is True
    assert result.missing_details == ()
    assert expected_action in result.eligible_actions


@pytest.mark.parametrize(
    "reason_code",
    list(NDRReasonCode),
)
def test_workflow_is_not_ready_when_details_are_missing(
    engine,
    reason_code,
):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=reason_code,
        collected_details={},
    )

    result = engine.evaluate(conversation)

    assert result.ready_for_resolution is False
    assert result.missing_details
    assert result.eligible_actions == ()


def test_workflow_does_not_modify_original_conversation(engine):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.ADDRESS_ISSUE,
        collected_details={
            "line1": "12 Main Street",
            "landmark": "Near Bus Stand",
            "city": "Chennai",
            "pincode": "600001",
        },
    )

    original_details = conversation.collected_details.copy()

    engine.evaluate(conversation)

    assert conversation.collected_details == original_details


@pytest.mark.parametrize(
    ("reason_code", "details", "expected_invalid_field"),
    [
        (
            NDRReasonCode.CUSTOMER_NOT_REACHABLE,
            {
                "availability": "maybe",
                "delivery_slot": "morning",
            },
            "availability",
        ),
        (
            NDRReasonCode.CUSTOMER_REFUSED,
            {
                "refusal_reason": "Customer unavailable",
                "delivery_intent": "not_sure",
            },
            "delivery_intent",
        ),
        (
            NDRReasonCode.COD_NOT_READY,
            {"payment_readiness": "cash_available"},
            "payment_readiness",
        ),
    ],
)
def test_workflow_rejects_invalid_decision_values(
    engine,
    reason_code,
    details,
    expected_invalid_field,
):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=reason_code,
        collected_details=details,
    )

    result = engine.evaluate(conversation)

    assert result.ready_for_resolution is False
    assert expected_invalid_field in result.invalid_details
    assert result.eligible_actions == ()


@pytest.mark.parametrize(
    ("reason_code", "details", "expected_invalid_field"),
    [
        (
            NDRReasonCode.CUSTOMER_NOT_REACHABLE,
            {
                "availability": "available",
                "delivery_slot": "night",
            },
            "delivery_slot",
        ),
        (
            NDRReasonCode.FUTURE_DELIVERY_REQUESTED,
            {
                "delivery_date": "2026-12-25",
                "delivery_slot": "night",
            },
            "delivery_slot",
        ),
        (
            NDRReasonCode.FUTURE_DELIVERY_REQUESTED,
            {
                "delivery_date": "25-12-2026",
                "delivery_slot": "morning",
            },
            "delivery_date",
        ),
        (
            NDRReasonCode.FUTURE_DELIVERY_REQUESTED,
            {
                "delivery_date": "2026-12-23",
                "delivery_slot": "morning",
            },
            "delivery_date",
        ),
        (
            NDRReasonCode.FUTURE_DELIVERY_REQUESTED,
            {
                "delivery_date": "2026-12-27",
                "delivery_slot": "morning",
            },
            "delivery_date",
        ),
        (
            NDRReasonCode.FUTURE_DELIVERY_REQUESTED,
            {
                "delivery_date": "2026-12-28",
                "delivery_slot": "morning",
            },
            "delivery_date",
        ),
    ],
)
def test_workflow_rejects_invalid_delivery_schedule(
    engine,
    reason_code,
    details,
    expected_invalid_field,
):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=reason_code,
        collected_details=details,
    )

    result = engine.evaluate(conversation)

    assert result.ready_for_resolution is False
    assert expected_invalid_field in result.invalid_details
    assert result.eligible_actions == ()



def test_unavailable_customer_requires_delivery_date_and_slot(engine):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        collected_details={
            "availability": "unavailable",
        },
    )

    result = engine.evaluate(conversation)

    assert result.ready_for_resolution is False
    assert set(result.missing_details) == {
        "delivery_date",
        "delivery_slot",
    }
    assert result.eligible_actions == ()



def test_unavailable_customer_with_valid_schedule_can_reattempt(engine):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        collected_details={
            "availability": "unavailable",
            "delivery_date": "2026-12-26",
            "delivery_slot": "afternoon",
        },
    )

    result = engine.evaluate(conversation)

    assert result.ready_for_resolution is True
    assert result.missing_details == ()
    assert ResolutionAction.REATTEMPT in result.eligible_actions



def test_unavailable_customer_rejects_past_delivery_date(engine):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        collected_details={
            "availability": "unavailable",
            "delivery_date": "2026-12-23",
            "delivery_slot": "afternoon",
        },
    )

    result = engine.evaluate(conversation)

    assert result.ready_for_resolution is False
    assert "delivery_date" in result.invalid_details
    assert result.eligible_actions == ()
