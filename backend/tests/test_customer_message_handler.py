import pytest
from app.agents.customer_message_handler import CustomerMessageHandler
from app.models.conversation import (
    ConversationState,
    MessageRole,
    NDRReasonCode,
    ResolutionAction,
)
from app.schemas.conversation import ConversationSchema


def make_conversation(
    state: ConversationState = ConversationState.AWAITING_CUSTOMER,
    action: ResolutionAction = ResolutionAction.NONE,
) -> ConversationSchema:
    return ConversationSchema(
        awb="TEST123456",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        state=state,
        action=action,
    )


def test_customer_message_is_appended():
    conversation = make_conversation()

    updated = CustomerMessageHandler.process_message(
        conversation,
        "Hello",
    )

    assert len(updated.messages) == 1
    assert updated.messages[0].text == "Hello"
    assert updated.messages[0].role == MessageRole.CUSTOMER
    assert conversation.messages == []


def test_affirmative_confirmation_moves_to_action_pending():
    conversation = make_conversation(
        state=ConversationState.AWAITING_CONFIRMATION,
        action=ResolutionAction.REATTEMPT,
    )

    updated = CustomerMessageHandler.process_message(
        conversation,
        "yes",
    )

    assert updated.customer_confirmed is True
    assert updated.state == ConversationState.ACTION_PENDING


def test_negative_confirmation_returns_to_detail_collection():
    conversation = make_conversation(
        state=ConversationState.AWAITING_CONFIRMATION,
        action=ResolutionAction.REATTEMPT,
    )

    updated = CustomerMessageHandler.process_message(
        conversation,
        "no",
    )

    assert updated.customer_confirmed is False
    assert updated.state == ConversationState.COLLECTING_DETAILS


def test_ambiguous_confirmation_does_not_authorize_action():
    conversation = make_conversation(
        state=ConversationState.AWAITING_CONFIRMATION,
        action=ResolutionAction.REATTEMPT,
    )

    updated = CustomerMessageHandler.process_message(
        conversation,
        "yes but tomorrow",
    )

    assert updated.customer_confirmed is False
    assert updated.state == ConversationState.AWAITING_CONFIRMATION


def test_stop_opts_out_customer():
    conversation = make_conversation()

    updated = CustomerMessageHandler.process_message(
        conversation,
        "STOP",
    )

    assert updated.state == ConversationState.OPTED_OUT
    assert updated.messages[-1].text == "STOP"


def test_stop_works_before_first_assistant_message():
    conversation = make_conversation(
        state=ConversationState.CREATED,
    )

    updated = CustomerMessageHandler.process_message(
        conversation,
        "STOP",
    )

    assert updated.state == ConversationState.OPTED_OUT


def test_closed_conversation_rejects_new_messages():
    conversation = make_conversation(
        state=ConversationState.CLOSED,
    )

    with pytest.raises(ValueError, match="closed conversation"):
        CustomerMessageHandler.process_message(
            conversation,
            "Hello",
        )


def test_first_reminder_is_recorded():
    conversation = make_conversation()

    updated = CustomerMessageHandler.record_reminder(conversation)

    assert updated.reminder_count == 1
    assert conversation.reminder_count == 0


def test_second_reminder_is_rejected():
    conversation = make_conversation()
    conversation = CustomerMessageHandler.record_reminder(conversation)

    with pytest.raises(ValueError, match="maximum of one reminder"):
        CustomerMessageHandler.record_reminder(conversation)


def test_reminder_is_rejected_for_opted_out_customer():
    conversation = make_conversation(
        state=ConversationState.OPTED_OUT,
    )

    with pytest.raises(ValueError, match="current conversation state"):
        CustomerMessageHandler.record_reminder(conversation)


@pytest.mark.parametrize(
    "state",
    [
        ConversationState.CREATED,
        ConversationState.AWAITING_CUSTOMER,
        ConversationState.COLLECTING_DETAILS,
        ConversationState.AWAITING_CONFIRMATION,
        ConversationState.ACTION_PENDING,
        ConversationState.RESOLVED,
        ConversationState.ESCALATED,
        ConversationState.OPTED_OUT,
    ],
)
def test_stop_sets_customer_opted_out_for_every_state(state):
    conversation = make_conversation(
        state=state,
        action=(
            ResolutionAction.REATTEMPT
            if state
            in {
                ConversationState.AWAITING_CONFIRMATION,
                ConversationState.ACTION_PENDING,
            }
            else ResolutionAction.NONE
        ),
    )

    if state == ConversationState.ACTION_PENDING:
        conversation = conversation.model_copy(update={"customer_confirmed": True})

    updated = CustomerMessageHandler.process_message(
        conversation,
        "STOP",
    )

    assert updated.customer_opted_out is True
    assert updated.messages[-1].text == "STOP"


@pytest.mark.parametrize(
    ("state", "expected_state"),
    [
        (ConversationState.ACTION_PENDING, ConversationState.ACTION_PENDING),
        (ConversationState.RESOLVED, ConversationState.RESOLVED),
        (ConversationState.ESCALATED, ConversationState.ESCALATED),
        (ConversationState.OPTED_OUT, ConversationState.OPTED_OUT),
    ],
)
def test_stop_preserves_terminal_or_pending_workflow_state(
    state,
    expected_state,
):
    conversation = make_conversation(
        state=state,
        action=(
            ResolutionAction.REATTEMPT
            if state == ConversationState.ACTION_PENDING
            else ResolutionAction.NONE
        ),
    )

    if state == ConversationState.ACTION_PENDING:
        conversation = conversation.model_copy(update={"customer_confirmed": True})

    updated = CustomerMessageHandler.process_message(
        conversation,
        "STOP",
    )

    assert updated.state == expected_state
    assert updated.customer_opted_out is True
