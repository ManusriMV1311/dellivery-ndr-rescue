from typing import ClassVar

from app.agents.conversation_state_machine import ConversationStateMachine
from app.agents.customer_message_handler import CustomerMessageHandler
from app.models.conversation import (
    ConversationState,
    CustomerLanguage,
    NDRReasonCode,
)
from app.schemas.conversation import ConversationSchema
from app.schemas.ndr import NDRRecordSchema
from app.services.conversation_repository import (
    InMemoryConversationRepository,
)


class UnsupportedNDRReasonError(ValueError):
    """Raised when an NDR reason has no supported workflow."""


class ConversationOrchestrator:
    """Coordinates conversation creation, state and customer messages."""

    LANGUAGE_MAP: ClassVar[dict[str, CustomerLanguage]] = {
        "en": CustomerLanguage.ENGLISH,
        "english": CustomerLanguage.ENGLISH,
        "hi": CustomerLanguage.HINDI,
        "hindi": CustomerLanguage.HINDI,
        "hinglish": CustomerLanguage.HINGLISH,
        "ta": CustomerLanguage.TAMIL,
        "tamil": CustomerLanguage.TAMIL,
    }

    def __init__(
        self,
        repository: InMemoryConversationRepository,
    ) -> None:
        self.repository = repository

    @classmethod
    def _resolve_language(
        cls,
        preferred_language: str | None,
    ) -> CustomerLanguage:
        """Map the customer's preferred language to a supported language."""

        if not preferred_language:
            return CustomerLanguage.UNKNOWN

        normalized = preferred_language.strip().lower()

        return cls.LANGUAGE_MAP.get(
            normalized,
            CustomerLanguage.UNKNOWN,
        )

    @staticmethod
    def _resolve_reason(reason_code: str) -> NDRReasonCode:
        """Validate the NDR reason against supported workflows."""

        try:
            return NDRReasonCode(reason_code.strip().upper())
        except ValueError as exc:
            raise UnsupportedNDRReasonError(
                f"Unsupported NDR reason code: {reason_code}"
            ) from exc

    def create_from_ndr(
        self,
        record: NDRRecordSchema,
    ) -> ConversationSchema:
        """Create a conversation from a validated NDR record."""

        reason_code = self._resolve_reason(record.reason_code)

        conversation = ConversationSchema(
            awb=record.awb,
            reason_code=reason_code,
            language=self._resolve_language(record.customer.preferred_language),
        )

        conversation = ConversationStateMachine.transition(
            conversation,
            ConversationState.AWAITING_CUSTOMER,
        )

        return self.repository.create(conversation)

    def get_conversation(
        self,
        conversation_id: str,
    ) -> ConversationSchema:
        """Retrieve a conversation by its ID."""

        return self.repository.get(conversation_id)

    def process_customer_message(
        self,
        conversation_id: str,
        text: str,
    ) -> ConversationSchema:
        """Process a customer message and persist the updated state."""

        conversation = self.repository.get(conversation_id)

        updated = CustomerMessageHandler.process_message(
            conversation,
            text,
        )

        return self.repository.update(updated)
