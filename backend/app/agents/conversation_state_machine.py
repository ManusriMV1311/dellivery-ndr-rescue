from datetime import UTC, datetime
from typing import ClassVar

from app.models.conversation import ConversationState, ResolutionAction
from app.schemas.conversation import ConversationSchema


class InvalidStateTransitionError(ValueError):
    """Raised when a conversation attempts an invalid state transition."""


class ConversationStateMachine:
    """Controls valid conversation state transitions."""

    ALLOWED_TRANSITIONS: ClassVar[dict[ConversationState, set[ConversationState]]] = {
        ConversationState.CREATED: {
            ConversationState.AWAITING_CUSTOMER,
            ConversationState.OPTED_OUT,
            ConversationState.ESCALATED,
            ConversationState.CLOSED,
        },
        ConversationState.AWAITING_CUSTOMER: {
            ConversationState.COLLECTING_DETAILS,
            ConversationState.ESCALATED,
            ConversationState.OPTED_OUT,
            ConversationState.CLOSED,
        },
        ConversationState.COLLECTING_DETAILS: {
            ConversationState.AWAITING_CONFIRMATION,
            ConversationState.ESCALATED,
            ConversationState.OPTED_OUT,
            ConversationState.CLOSED,
        },
        ConversationState.AWAITING_CONFIRMATION: {
            ConversationState.COLLECTING_DETAILS,
            ConversationState.ACTION_PENDING,
            ConversationState.ESCALATED,
            ConversationState.OPTED_OUT,
            ConversationState.CLOSED,
        },
        ConversationState.ACTION_PENDING: {
            ConversationState.RESOLVED,
            ConversationState.ESCALATED,
        },
        ConversationState.RESOLVED: {
            ConversationState.CLOSED,
        },
        ConversationState.ESCALATED: {
            ConversationState.CLOSED,
        },
        ConversationState.OPTED_OUT: {
            ConversationState.CLOSED,
        },
        ConversationState.CLOSED: set(),
    }

    @classmethod
    def transition(
        cls,
        conversation: ConversationSchema,
        target: ConversationState,
    ) -> ConversationSchema:
        """Validate and return a conversation with its new state."""

        allowed = cls.ALLOWED_TRANSITIONS[conversation.state]

        if target not in allowed:
            raise InvalidStateTransitionError(
                f"Transition from {conversation.state.value} "
                f"to {target.value} is not allowed"
            )

        if (
            target == ConversationState.AWAITING_CONFIRMATION
            and conversation.action == ResolutionAction.NONE
        ):
            raise InvalidStateTransitionError(
                "A resolution action must be selected before confirmation"
            )

        if target == ConversationState.ACTION_PENDING:
            if not conversation.customer_confirmed:
                raise InvalidStateTransitionError(
                    "Customer confirmation is required before TMS execution"
                )

            if conversation.action == ResolutionAction.NONE:
                raise InvalidStateTransitionError(
                    "A resolution action must be selected before TMS execution"
                )

        return conversation.model_copy(
            update={
                "state": target,
                "updated_at": datetime.now(UTC),
            }
        )
