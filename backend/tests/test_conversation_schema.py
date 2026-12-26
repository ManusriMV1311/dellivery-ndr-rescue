import pytest
from app.models.conversation import (
    ConversationState,
    CustomerLanguage,
    MessageRole,
    NDRReasonCode,
    ResolutionAction,
)
from app.schemas.conversation import (
    ConversationMessage,
    ConversationSchema,
)
from pydantic import ValidationError


def test_conversation_creates_with_defaults():
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
    )

    assert conversation.state == ConversationState.CREATED
    assert conversation.language == CustomerLanguage.UNKNOWN
    assert conversation.action == ResolutionAction.NONE
    assert conversation.customer_confirmed is False
    assert conversation.reminder_count == 0
    assert conversation.messages == []


def test_conversation_generates_unique_ids():
    first = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
    )

    second = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
    )

    assert first.conversation_id != second.conversation_id


def test_conversation_accepts_valid_message():
    message = ConversationMessage(
        role=MessageRole.CUSTOMER,
        text="Please deliver tomorrow.",
    )

    assert message.role == MessageRole.CUSTOMER
    assert message.text == "Please deliver tomorrow."
    assert message.timestamp.tzinfo is not None


def test_conversation_rejects_empty_message():
    with pytest.raises(ValidationError):
        ConversationMessage(
            role=MessageRole.CUSTOMER,
            text="",
        )


def test_conversation_rejects_more_than_one_reminder():
    with pytest.raises(ValidationError):
        ConversationSchema(
            awb="DLVS41149B6E",
            reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
            reminder_count=2,
        )


def test_conversation_rejects_invalid_state():
    with pytest.raises(ValidationError):
        ConversationSchema(
            awb="DLVS41149B6E",
            reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
            state="INVALID_STATE",
        )


def test_conversation_rejects_unexpected_fields():
    with pytest.raises(ValidationError):
        ConversationSchema(
            awb="DLVS41149B6E",
            reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
            unexpected_field="not allowed",
        )


def test_conversation_details_are_independent():
    first = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
    )

    second = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
    )

    first.collected_details["date"] = "2026-12-24"

    assert "date" not in second.collected_details
