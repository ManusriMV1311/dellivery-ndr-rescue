import pytest
from app.models.conversation import (
    ConversationState,
    NDRReasonCode,
)
from app.schemas.conversation import ConversationSchema
from app.services.conversation_repository import (
    ConversationNotFoundError,
    InMemoryConversationRepository,
)


@pytest.fixture
def repository() -> InMemoryConversationRepository:
    return InMemoryConversationRepository()


@pytest.fixture
def conversation() -> ConversationSchema:
    return ConversationSchema(
        awb="AWB-001",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
    )


def test_create_and_get_conversation(
    repository: InMemoryConversationRepository,
    conversation: ConversationSchema,
) -> None:
    repository.create(conversation)

    retrieved = repository.get(conversation.conversation_id)

    assert retrieved.conversation_id == conversation.conversation_id
    assert retrieved.awb == "AWB-001"
    assert retrieved.state == ConversationState.CREATED


def test_create_rejects_duplicate_conversation(
    repository: InMemoryConversationRepository,
    conversation: ConversationSchema,
) -> None:
    repository.create(conversation)

    with pytest.raises(ValueError, match="already exists"):
        repository.create(conversation)


def test_get_rejects_unknown_conversation(
    repository: InMemoryConversationRepository,
) -> None:
    with pytest.raises(
        ConversationNotFoundError,
        match="Conversation not found",
    ):
        repository.get("unknown-id")


def test_update_conversation(
    repository: InMemoryConversationRepository,
    conversation: ConversationSchema,
) -> None:
    repository.create(conversation)

    updated = conversation.model_copy(
        update={"state": ConversationState.AWAITING_CUSTOMER}
    )

    repository.update(updated)

    retrieved = repository.get(conversation.conversation_id)

    assert retrieved.state == ConversationState.AWAITING_CUSTOMER


def test_update_rejects_unknown_conversation(
    repository: InMemoryConversationRepository,
    conversation: ConversationSchema,
) -> None:
    with pytest.raises(
        ConversationNotFoundError,
        match="Conversation not found",
    ):
        repository.update(conversation)


def test_get_returns_independent_copy(
    repository: InMemoryConversationRepository,
    conversation: ConversationSchema,
) -> None:
    repository.create(conversation)

    retrieved = repository.get(conversation.conversation_id)
    retrieved.awb = "MODIFIED-AWB"

    stored = repository.get(conversation.conversation_id)

    assert stored.awb == "AWB-001"
