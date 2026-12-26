import pytest
from app.agents.conversation_orchestrator import (
    ConversationOrchestrator,
    UnsupportedNDRReasonError,
)
from app.models.conversation import (
    ConversationState,
    CustomerLanguage,
    NDRReasonCode,
)
from app.schemas.ndr import (
    AddressSchema,
    CustomerSchema,
    NDRRecordSchema,
)
from app.services.conversation_repository import (
    InMemoryConversationRepository,
)


@pytest.fixture
def orchestrator() -> ConversationOrchestrator:
    return ConversationOrchestrator(InMemoryConversationRepository())


def make_record(
    reason_code: str = "CUSTOMER_NOT_REACHABLE",
    language: str | None = "en",
) -> NDRRecordSchema:
    return NDRRecordSchema(
        ndr_id="ndr-001",
        awb="AWB-001",
        brand="test-brand",
        reason_code=reason_code,
        courier_remark="Customer unavailable",
        attempt_no=1,
        attempted_at="2026-12-24T10:00:00Z",
        payment_mode="COD",
        cod_amount=1499,
        customer=CustomerSchema(
            name="Test Customer",
            phone="9000000000",
            preferred_language=language,
        ),
        address=AddressSchema(
            line1="Test Street",
            city="Chennai",
            pincode="600001",
        ),
        items=[],
    )


def test_create_conversation_from_ndr(
    orchestrator: ConversationOrchestrator,
) -> None:
    conversation = orchestrator.create_from_ndr(make_record())

    assert conversation.awb == "AWB-001"
    assert conversation.reason_code == NDRReasonCode.CUSTOMER_NOT_REACHABLE
    assert conversation.language == CustomerLanguage.ENGLISH
    assert conversation.state == ConversationState.AWAITING_CUSTOMER


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("en", CustomerLanguage.ENGLISH),
        ("hi", CustomerLanguage.HINDI),
        ("hinglish", CustomerLanguage.HINGLISH),
        ("ta", CustomerLanguage.TAMIL),
        ("unknown-language", CustomerLanguage.UNKNOWN),
        (None, CustomerLanguage.UNKNOWN),
    ],
)
def test_language_mapping(
    orchestrator: ConversationOrchestrator,
    language: str | None,
    expected: CustomerLanguage,
) -> None:
    conversation = orchestrator.create_from_ndr(make_record(language=language))

    assert conversation.language == expected


def test_unsupported_reason_is_rejected(
    orchestrator: ConversationOrchestrator,
) -> None:
    with pytest.raises(UnsupportedNDRReasonError):
        orchestrator.create_from_ndr(make_record(reason_code="UNSUPPORTED_REASON"))


def test_process_customer_message(
    orchestrator: ConversationOrchestrator,
) -> None:
    conversation = orchestrator.create_from_ndr(make_record())

    updated = orchestrator.process_customer_message(
        conversation.conversation_id,
        "Hello",
    )

    assert len(updated.messages) == 1
    assert updated.messages[0].text == "Hello"

    retrieved = orchestrator.get_conversation(conversation.conversation_id)

    assert len(retrieved.messages) == 1


def test_process_stop_message(
    orchestrator: ConversationOrchestrator,
) -> None:
    conversation = orchestrator.create_from_ndr(make_record())

    updated = orchestrator.process_customer_message(
        conversation.conversation_id,
        "STOP",
    )

    assert updated.customer_opted_out is True
    assert updated.state == ConversationState.OPTED_OUT


@pytest.mark.parametrize(
    ("preferred_language", "expected_language"),
    [
        ("en", "en"),
        ("hi", "hi"),
        ("hinglish", "hinglish"),
        ("ta", "ta"),
        ("unknown-language", "unknown"),
        (None, "unknown"),
    ],
)
def test_create_from_ndr_preserves_preferred_language(
    orchestrator: ConversationOrchestrator,
    preferred_language: str | None,
    expected_language: str,
) -> None:
    conversation = orchestrator.create_from_ndr(
        make_record(language=preferred_language)
    )

    assert conversation.language.value == expected_language
