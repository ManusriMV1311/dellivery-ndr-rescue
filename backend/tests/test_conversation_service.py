from datetime import date

import pytest
from app.agents.ndr_workflow_engine import NDRWorkflowEngine
from app.models.conversation import (
    ConversationState,
    CustomerLanguage,
    NDRReasonCode,
    ResolutionAction,
)
from app.schemas.conversation import ConversationSchema
from app.services.conversation_service import ConversationService


@pytest.fixture
def service():
    engine = NDRWorkflowEngine(today_provider=lambda: date(2026, 12, 24))
    return ConversationService(workflow_engine=engine)


@pytest.fixture
def ready_conversation():
    return ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        state=ConversationState.COLLECTING_DETAILS,
        collected_details={
            "availability": "available",
            "delivery_slot": "morning",
        },
    )


# ---------------------------------------------------------
# Existing English workflow tests
# ---------------------------------------------------------


def test_collects_details_and_proposes_resolution(service):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        state=ConversationState.AWAITING_CUSTOMER,
    )

    updated, reply = service.process_message(
        conversation,
        "I am available, afternoon",
    )

    assert updated.state == ConversationState.AWAITING_CONFIRMATION
    assert updated.action == ResolutionAction.REATTEMPT
    assert updated.customer_confirmed is False
    assert updated.collected_details["delivery_date"] == "2026-12-24"
    assert updated.collected_details["delivery_slot"] == "afternoon"
    assert "2026-12-24" in reply
    assert "afternoon" in reply
    assert "YES" in reply
    assert "NO" in reply


def test_yes_moves_conversation_to_action_pending(
    service,
    ready_conversation,
):
    conversation = ready_conversation.model_copy(
        update={
            "state": ConversationState.AWAITING_CONFIRMATION,
            "action": ResolutionAction.REATTEMPT,
        }
    )

    updated, reply = service.process_message(
        conversation,
        "YES",
    )

    assert updated.state == ConversationState.ACTION_PENDING
    assert updated.customer_confirmed is True
    assert updated.action == ResolutionAction.REATTEMPT
    assert "confirmation" in reply.lower()


def test_no_clears_rejected_action_and_returns_to_detail_collection(
    service,
    ready_conversation,
):
    conversation = ready_conversation.model_copy(
        update={
            "state": ConversationState.AWAITING_CONFIRMATION,
            "action": ResolutionAction.REATTEMPT,
        }
    )

    updated, reply = service.process_message(
        conversation,
        "NO",
    )

    assert updated.state == ConversationState.COLLECTING_DETAILS
    assert updated.action == ResolutionAction.NONE
    assert updated.customer_confirmed is False
    assert "cancelled" in reply.lower()


def test_no_does_not_immediately_repeat_previous_proposal(
    service,
    ready_conversation,
):
    conversation = ready_conversation.model_copy(
        update={
            "state": ConversationState.AWAITING_CONFIRMATION,
            "action": ResolutionAction.REATTEMPT,
        }
    )

    updated, _ = service.process_message(
        conversation,
        "NO",
    )

    assert updated.state == ConversationState.COLLECTING_DETAILS
    assert updated.action == ResolutionAction.NONE

    updated, reply = service.process_message(
        updated,
        "I am available, afternoon",
    )

    assert updated.state == ConversationState.AWAITING_CONFIRMATION
    assert updated.action == ResolutionAction.REATTEMPT
    assert "proposed resolution" in reply.lower()


def test_ambiguous_confirmation_does_not_authorize_action(
    service,
    ready_conversation,
):
    conversation = ready_conversation.model_copy(
        update={
            "state": ConversationState.AWAITING_CONFIRMATION,
            "action": ResolutionAction.REATTEMPT,
        }
    )

    updated, reply = service.process_message(
        conversation,
        "maybe",
    )

    assert updated.state == ConversationState.AWAITING_CONFIRMATION
    assert updated.customer_confirmed is False
    assert updated.action == ResolutionAction.REATTEMPT
    assert "YES" in reply
    assert "NO" in reply


def test_stop_prevents_further_workflow_processing(
    service,
    ready_conversation,
):
    updated, reply = service.process_message(
        ready_conversation,
        "STOP",
    )

    assert updated.customer_opted_out is True
    assert updated.state == ConversationState.OPTED_OUT
    assert "opted out" in reply.lower()


def test_invalid_details_do_not_produce_a_resolution(service):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        state=ConversationState.COLLECTING_DETAILS,
        collected_details={
            "availability": "maybe",
            "delivery_slot": "morning",
        },
    )

    updated, reply = service.process_message(
        conversation,
        "I am not sure",
    )

    assert updated.state == ConversationState.COLLECTING_DETAILS
    assert updated.action == ResolutionAction.NONE
    assert "invalid" in reply.lower()


# ---------------------------------------------------------
# Multilingual confirmation response tests
# ---------------------------------------------------------


@pytest.mark.parametrize(
    ("language", "expected_text"),
    [
        (
            CustomerLanguage.HINDI,
            "आपकी पुष्टि प्राप्त हो गई है।",
        ),
        (
            CustomerLanguage.HINGLISH,
            "Aapki confirmation receive ho gayi hai.",
        ),
        (
            CustomerLanguage.TAMIL,
            "உங்கள் உறுதிப்படுத்தல் பெறப்பட்டது.",
        ),
    ],
)
def test_confirmation_response_uses_customer_language(
    service,
    ready_conversation,
    language,
    expected_text,
):
    conversation = ready_conversation.model_copy(
        update={
            "state": ConversationState.AWAITING_CONFIRMATION,
            "action": ResolutionAction.REATTEMPT,
            "language": language,
        }
    )

    updated, reply = service.process_message(
        conversation,
        "YES",
    )

    assert updated.state == ConversationState.ACTION_PENDING
    assert updated.customer_confirmed is True
    assert reply == expected_text


# ---------------------------------------------------------
# Multilingual ambiguous confirmation tests
# ---------------------------------------------------------


@pytest.mark.parametrize(
    ("language", "expected_text"),
    [
        (
            CustomerLanguage.HINDI,
            ("कृपया कार्रवाई की पुष्टि के लिए YES या रद्द करने के लिए NO लिखें।"),
        ),
        (
            CustomerLanguage.HINGLISH,
            (
                "Action confirm karne ke liye YES aur cancel "
                "karne ke liye NO reply karein."
            ),
        ),
        (
            CustomerLanguage.TAMIL,
            ("நடவடிக்கையை உறுதிப்படுத்த YES என்றும் ரத்து செய்ய NO என்றும் பதிலளிக்கவும்."),
        ),
    ],
)
def test_ambiguous_confirmation_uses_customer_language(
    service,
    ready_conversation,
    language,
    expected_text,
):
    conversation = ready_conversation.model_copy(
        update={
            "state": ConversationState.AWAITING_CONFIRMATION,
            "action": ResolutionAction.REATTEMPT,
            "language": language,
        }
    )

    updated, reply = service.process_message(
        conversation,
        "maybe",
    )

    assert updated.state == ConversationState.AWAITING_CONFIRMATION
    assert updated.customer_confirmed is False
    assert reply == expected_text


# ---------------------------------------------------------
# Multilingual opt-out response tests
# ---------------------------------------------------------


@pytest.mark.parametrize(
    ("language", "expected_text"),
    [
        (
            CustomerLanguage.HINDI,
            (
                "आपको डिलीवरी नोटिफिकेशन से हटा दिया गया है। "
                "अब आपको कोई और संदेश नहीं भेजा जाएगा।"
            ),
        ),
        (
            CustomerLanguage.HINGLISH,
            (
                "Aapko delivery notifications se opt out kar diya gaya hai. "
                "Ab aapko koi aur message nahi bheja jayega."
            ),
        ),
        (
            CustomerLanguage.TAMIL,
            (
                "டெலிவரி அறிவிப்புகளிலிருந்து நீங்கள் விலகிவிட்டீர்கள். "
                "இனி உங்களுக்கு வேறு செய்திகள் அனுப்பப்படாது."
            ),
        ),
    ],
)
def test_opt_out_response_uses_customer_language(
    service,
    ready_conversation,
    language,
    expected_text,
):
    conversation = ready_conversation.model_copy(update={"language": language})

    updated, reply = service.process_message(
        conversation,
        "STOP",
    )

    assert updated.customer_opted_out is True
    assert updated.state == ConversationState.OPTED_OUT
    assert reply == expected_text

def test_unavailable_to_available_replaces_stale_delivery_details(service):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        state=ConversationState.COLLECTING_DETAILS,
        collected_details={
            "availability": "unavailable",
            "delivery_date": "2026-12-26",
            "delivery_slot": "morning",
        },
    )

    updated, _ = service.process_message(
        conversation,
        "I am available, evening",
    )

    assert updated.collected_details["availability"] == "available"
    assert updated.collected_details["delivery_date"] == "2026-12-24"
    assert updated.collected_details["delivery_slot"] == "evening"


def test_unavailable_to_available_without_new_slot_clears_stale_slot(service):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        state=ConversationState.COLLECTING_DETAILS,
        collected_details={
            "availability": "unavailable",
            "delivery_date": "2026-12-26",
            "delivery_slot": "morning",
        },
    )

    updated, _ = service.process_message(
        conversation,
        "I am available",
    )

    assert updated.collected_details["availability"] == "available"
    assert "delivery_date" not in updated.collected_details
    assert "delivery_slot" not in updated.collected_details
    assert updated.state == ConversationState.COLLECTING_DETAILS