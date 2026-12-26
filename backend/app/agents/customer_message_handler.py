from datetime import UTC, datetime
from typing import ClassVar

from app.agents.conversation_state_machine import ConversationStateMachine
from app.models.conversation import (
    ConversationState,
    MessageRole,
)
from app.schemas.conversation import (
    ConversationMessage,
    ConversationSchema,
)


class CustomerMessageHandler:
    """Processes customer messages without executing external actions."""

    AFFIRMATIVE_RESPONSES: ClassVar[set[str]] = {
        "yes",
        "yeah",
        "yep",
        "ok",
        "okay",
        "confirm",
        "confirmed",
        "proceed",
        "haan",
        "han",
        "haa",
        "haan ji",
        "theek hai",
        "thik hai",
        "हाँ",
        "हां",
        "जी हाँ",
        "ठीक है",
        "ஆம்",
        "ஆமாம்",
        "சரி",
    }

    NEGATIVE_RESPONSES: ClassVar[set[str]] = {
        "no",
        "nope",
        "cancel",
        "don't",
        "do not",
        "nahi",
        "nahin",
        "नहीं",
        "ना",
        "வேண்டாம்",
        "இல்லை",
    }

    STOP_RESPONSES: ClassVar[set[str]] = {
        "stop",
        "unsubscribe",
        "opt out",
        "நிறுத்து",
        "நிறுத்துங்கள்",
        "बंद करो",
        "मैसेज मत भेजो",
    }

    @staticmethod
    def _normalize(text: str) -> str:
        """Normalize whitespace and surrounding punctuation."""
        return text.strip().lower().strip(".,!?;:'\"।")

    @staticmethod
    def _copy_conversation(
        conversation: ConversationSchema,
        **updates: object,
    ) -> ConversationSchema:
        """Create a validated independent conversation instance."""
        data = conversation.model_dump()
        data.update(updates)
        return ConversationSchema.model_validate(data)

    @classmethod
    def process_message(
        cls,
        conversation: ConversationSchema,
        text: str,
    ) -> ConversationSchema:
        """Append and process one incoming customer message."""

        if conversation.state == ConversationState.CLOSED:
            raise ValueError("Cannot process messages for a closed conversation")

        message = ConversationMessage(
            role=MessageRole.CUSTOMER,
            text=text,
        )

        updated_messages = [*conversation.messages, message]
        normalized = cls._normalize(text)

        updated = cls._copy_conversation(
            conversation,
            messages=updated_messages,
            updated_at=datetime.now(UTC),
        )

        # Respect opt-out before processing any other response.
        if normalized in cls.STOP_RESPONSES:
            opted_out = cls._copy_conversation(
                updated,
                customer_opted_out=True,
            )

            if conversation.state in {
                ConversationState.ACTION_PENDING,
                ConversationState.RESOLVED,
                ConversationState.ESCALATED,
                ConversationState.OPTED_OUT,
            }:
                return opted_out

            return ConversationStateMachine.transition(
                opted_out,
                ConversationState.OPTED_OUT,
            )

        # Interpret confirmation only when confirmation is expected.
        if conversation.state == ConversationState.AWAITING_CONFIRMATION:
            if normalized in cls.AFFIRMATIVE_RESPONSES:
                confirmed = cls._copy_conversation(
                    updated,
                    customer_confirmed=True,
                )
                return ConversationStateMachine.transition(
                    confirmed,
                    ConversationState.ACTION_PENDING,
                )

            if normalized in cls.NEGATIVE_RESPONSES:
                rejected = cls._copy_conversation(
                    updated,
                    customer_confirmed=False,
                )
                return ConversationStateMachine.transition(
                    rejected,
                    ConversationState.COLLECTING_DETAILS,
                )

        return updated

    @classmethod
    def record_reminder(
        cls,
        conversation: ConversationSchema,
    ) -> ConversationSchema:
        """Record the single permitted reminder."""

        if conversation.state in {
            ConversationState.CLOSED,
            ConversationState.OPTED_OUT,
            ConversationState.RESOLVED,
            ConversationState.ESCALATED,
        }:
            raise ValueError(
                "A reminder cannot be sent in the current conversation state"
            )

        if conversation.reminder_count >= 1:
            raise ValueError("The maximum of one reminder has been reached")

        return cls._copy_conversation(
            conversation,
            reminder_count=conversation.reminder_count + 1,
            updated_at=datetime.now(UTC),
        )
