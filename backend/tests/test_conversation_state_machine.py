import pytest
from app.agents.conversation_state_machine import (
    ConversationStateMachine,
    InvalidStateTransitionError,
)
from app.models.conversation import (
    ConversationState,
    NDRReasonCode,
    ResolutionAction,
)
from app.schemas.conversation import ConversationSchema


@pytest.fixture
def conversation():
    return ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
    )


def test_created_can_transition_to_awaiting_customer(conversation):
    updated = ConversationStateMachine.transition(
        conversation,
        ConversationState.AWAITING_CUSTOMER,
    )

    assert updated.state == ConversationState.AWAITING_CUSTOMER
    assert conversation.state == ConversationState.CREATED


def test_awaiting_customer_can_transition_to_collecting_details(
    conversation,
):
    conversation = ConversationStateMachine.transition(
        conversation,
        ConversationState.AWAITING_CUSTOMER,
    )

    updated = ConversationStateMachine.transition(
        conversation,
        ConversationState.COLLECTING_DETAILS,
    )

    assert updated.state == ConversationState.COLLECTING_DETAILS


def test_action_requires_selection_before_confirmation(conversation):
    conversation = ConversationStateMachine.transition(
        conversation,
        ConversationState.AWAITING_CUSTOMER,
    )
    conversation = ConversationStateMachine.transition(
        conversation,
        ConversationState.COLLECTING_DETAILS,
    )

    with pytest.raises(
        InvalidStateTransitionError,
        match="resolution action must be selected",
    ):
        ConversationStateMachine.transition(
            conversation,
            ConversationState.AWAITING_CONFIRMATION,
        )


def test_customer_confirmation_required_before_action_pending(
    conversation,
):
    conversation = conversation.model_copy(
        update={
            "state": ConversationState.AWAITING_CONFIRMATION,
            "action": ResolutionAction.REATTEMPT,
            "customer_confirmed": False,
        }
    )

    with pytest.raises(
        InvalidStateTransitionError,
        match="Customer confirmation is required",
    ):
        ConversationStateMachine.transition(
            conversation,
            ConversationState.ACTION_PENDING,
        )


def test_action_pending_requires_selected_action(conversation):
    conversation = conversation.model_copy(
        update={
            "state": ConversationState.AWAITING_CONFIRMATION,
            "customer_confirmed": True,
            "action": ResolutionAction.NONE,
        }
    )

    with pytest.raises(
        InvalidStateTransitionError,
        match="resolution action must be selected",
    ):
        ConversationStateMachine.transition(
            conversation,
            ConversationState.ACTION_PENDING,
        )


def test_confirmed_customer_can_enter_action_pending(conversation):
    conversation = conversation.model_copy(
        update={
            "state": ConversationState.AWAITING_CONFIRMATION,
            "action": ResolutionAction.REATTEMPT,
            "customer_confirmed": True,
        }
    )

    updated = ConversationStateMachine.transition(
        conversation,
        ConversationState.ACTION_PENDING,
    )

    assert updated.state == ConversationState.ACTION_PENDING


def test_action_pending_can_be_resolved(conversation):
    conversation = conversation.model_copy(
        update={
            "state": ConversationState.ACTION_PENDING,
            "action": ResolutionAction.REATTEMPT,
            "customer_confirmed": True,
        }
    )

    updated = ConversationStateMachine.transition(
        conversation,
        ConversationState.RESOLVED,
    )

    assert updated.state == ConversationState.RESOLVED


def test_closed_conversation_cannot_transition(conversation):
    conversation = conversation.model_copy(update={"state": ConversationState.CLOSED})

    with pytest.raises(InvalidStateTransitionError):
        ConversationStateMachine.transition(
            conversation,
            ConversationState.AWAITING_CUSTOMER,
        )


def test_awaiting_customer_can_opt_out(conversation):
    conversation = ConversationStateMachine.transition(
        conversation,
        ConversationState.AWAITING_CUSTOMER,
    )

    updated = ConversationStateMachine.transition(
        conversation,
        ConversationState.OPTED_OUT,
    )

    assert updated.state == ConversationState.OPTED_OUT


def test_invalid_direct_transition_is_rejected(conversation):
    with pytest.raises(InvalidStateTransitionError):
        ConversationStateMachine.transition(
            conversation,
            ConversationState.RESOLVED,
        )
