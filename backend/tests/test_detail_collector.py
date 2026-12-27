import pytest
from app.agents.detail_collector import CustomerDetailCollector
from app.models.conversation import NDRReasonCode
from app.schemas.conversation import ConversationSchema


@pytest.mark.parametrize(
    ("reason_code", "message", "expected"),
    [
        (
            NDRReasonCode.CUSTOMER_NOT_REACHABLE,
            "I am available, afternoon",
            {
                "availability": "available",
                "delivery_slot": "afternoon",
            },
        ),
        (
            NDRReasonCode.FUTURE_DELIVERY_REQUESTED,
            "2026-12-25, morning",
            {
                "delivery_date": "2026-12-25",
                "delivery_slot": "morning",
            },
        ),
        (
            NDRReasonCode.ADDRESS_ISSUE,
            "12 Main Street, Near Bus Stand, Chennai, 600001",
            {
                "line1": "12 Main Street",
                "landmark": "Near Bus Stand",
                "city": "Chennai",
                "pincode": "600001",
            },
        ),
        (
            NDRReasonCode.CUSTOMER_REFUSED,
            "Customer unavailable, I want delivery",
            {
                "refusal_reason": "Customer unavailable",
                "delivery_intent": "wants_delivery",
            },
        ),
        (
            NDRReasonCode.COD_NOT_READY,
            "I prefer prepaid",
            {
                "payment_readiness": "prefers_prepaid",
            },
        ),
    ],
)
def test_collects_reason_specific_details(
    reason_code,
    message,
    expected,
):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=reason_code,
    )

    result = CustomerDetailCollector.collect(
        conversation,
        message,
    )

    assert result == expected


def test_empty_message_returns_no_details():
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.ADDRESS_ISSUE,
    )

    assert CustomerDetailCollector.collect(conversation, " ") == {}


def test_collection_does_not_modify_conversation():
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.COD_NOT_READY,
    )

    CustomerDetailCollector.collect(
        conversation,
        "I prefer prepaid",
    )

    assert conversation.collected_details == {}


def test_collects_refused_delivery_intent():
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_REFUSED,
    )

    result = CustomerDetailCollector.collect(
        conversation,
        "Customer unavailable, I want delivery",
    )

    assert result["refusal_reason"] == "Customer unavailable"
    assert result["delivery_intent"] == "wants_delivery"


def test_collects_schedule_after_customer_requests_delivery():
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_REFUSED,
        collected_details={
            "refusal_reason": "Customer unavailable",
            "delivery_intent": "wants_delivery",
        },
    )

    result = CustomerDetailCollector.collect(
        conversation,
        "2026-12-25, afternoon",
    )

    assert result == {
        "delivery_date": "2026-12-25",
        "delivery_slot": "afternoon",
    }


def test_collects_refusal_intent():
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_REFUSED,
    )

    result = CustomerDetailCollector.collect(
        conversation,
        "Customer does not need delivery, cancel",
    )

    assert result["delivery_intent"] == "refuses_delivery"


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        (
            "Main available hoon, shaam",
            {
                "availability": "available",
                "delivery_slot": "evening",
            },
        ),
        (
            "मैं घर पर हूँ, सुबह",
            {
                "availability": "available",
                "delivery_slot": "morning",
            },
        ),
        (
            "நான் வீட்டில் இருக்கிறேன், மாலை",
            {
                "availability": "available",
                "delivery_slot": "evening",
            },
        ),
        (
            "Ghar par nahi hoon, dopahar",
            {
                "availability": "unavailable",
                "delivery_slot": "afternoon",
            },
        ),
        (
            "2026-12-26, shaam",
            {
                "delivery_date": "2026-12-26",
                "delivery_slot": "evening",
            },
        ),
        (
            "2026-12-26, காலை",
            {
                "delivery_date": "2026-12-26",
                "delivery_slot": "morning",
            },
        ),
    ],
)
def test_collects_multilingual_delivery_details(
    message,
    expected,
):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=(
            NDRReasonCode.FUTURE_DELIVERY_REQUESTED
            if message.startswith("2026")
            else NDRReasonCode.CUSTOMER_NOT_REACHABLE
        ),
    )

    result = CustomerDetailCollector.collect(
        conversation,
        message,
    )

    assert result == expected


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        (
            "Mujhe delivery chahiye",
            "wants_delivery",
        ),
        (
            "डिलीवरी चाहिए",
            "wants_delivery",
        ),
        (
            "டெலிவரி வேண்டும்",
            "wants_delivery",
        ),
        (
            "Delivery venam",
            "refuses_delivery",
        ),
        (
            "டெலிவரி வேண்டாம்",
            "refuses_delivery",
        ),
        (
            "डिलीवरी नहीं चाहिए",
            "refuses_delivery",
        ),
    ],
)
def test_collects_multilingual_delivery_intent(
    message,
    expected,
):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_REFUSED,
    )

    result = CustomerDetailCollector.collect(
        conversation,
        message,
    )

    assert result["delivery_intent"] == expected


@pytest.mark.parametrize(
    "message",
    [
        "I want to pay online",
        "Online payment panren",
        "ऑनलाइन पेमेंट",
        "ஆன்லைனில் பணம்",
    ],
)
def test_collects_multilingual_prepaid_preference(message):
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.COD_NOT_READY,
    )

    result = CustomerDetailCollector.collect(
        conversation,
        message,
    )

    assert result == {
        "payment_readiness": "prefers_prepaid",
    }


def test_unavailable_customer_collects_new_delivery_date_and_slot():
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        collected_details={"availability": "unavailable"},
    )

    result = CustomerDetailCollector.collect(
        conversation,
        "Please deliver on 2026-12-28, afternoon",
    )

    assert result == {
        "delivery_slot": "afternoon",
        "delivery_date": "2026-12-28",
    }


def test_available_customer_does_not_collect_unnecessary_new_date():
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        collected_details={"availability": "available"},
    )

    result = CustomerDetailCollector.collect(
        conversation,
        "I am available, afternoon",
    )

    assert result == {
        "availability": "available",
        "delivery_slot": "afternoon",
    }


def test_unavailable_customer_without_date_does_not_invent_date():
    conversation = ConversationSchema(
        awb="DLVS41149B6E",
        reason_code=NDRReasonCode.CUSTOMER_NOT_REACHABLE,
        collected_details={"availability": "unavailable"},
    )

    result = CustomerDetailCollector.collect(
        conversation,
        "Please deliver in the afternoon",
    )

    assert result == {"delivery_slot": "afternoon"}
