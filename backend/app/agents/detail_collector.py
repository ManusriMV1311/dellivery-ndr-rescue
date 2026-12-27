import re
from typing import ClassVar

from app.models.conversation import NDRReasonCode
from app.schemas.conversation import ConversationSchema


class CustomerDetailCollector:
    """Extract structured details from multilingual customer messages."""

    SLOT_ALIASES: ClassVar[dict[str, tuple[str, ...]]] = {
        "morning": (
            "morning",
            "subah",
            "सुबह",
            "kaalai",
            "காலை",
        ),
        "afternoon": (
            "afternoon",
            "dopahar",
            "दोपहर",
            "madhiyam",
            "மதியம்",
        ),
        "evening": (
            "evening",
            "shaam",
            "शाम",
            "maalai",
            "மாலை",
        ),
    }

    UNAVAILABLE_PHRASES: ClassVar[tuple[str, ...]] = (
        "unavailable",
        "not available",
        "not at home",
        "busy",
        "cannot come",
        "can't come",
        "nahi aa paunga",
        "nahi aa paungi",
        "ghar par nahi",
        "ghar pe nahi",
        "vyast",
        "व्यस्त",
        "उपलब्ध नहीं",
        "नहीं आ पाऊंगा",
        "नहीं आ पाऊंगी",
        "வீட்டில் இல்லை",
        "வர முடியாது",
        "வரமுடியாது",
        "வேலையாக இருக்கிறேன்",
    )

    AVAILABLE_PHRASES: ClassVar[tuple[str, ...]] = (
        "available",
        "i am free",
        "i am at home",
        "i can come",
        "naan available",
        "main available hoon",
        "ghar par hoon",
        "ghar pe hoon",
        "aa sakta hoon",
        "aa sakti hoon",
        "उपलब्ध हूं",
        "उपलब्ध हूँ",
        "घर पर हूं",
        "घर पर हूँ",
        "आ सकता हूं",
        "आ सकती हूं",
        "நான் வீட்டில் இருக்கிறேன்",
        "வீட்டில் இருக்கிறேன்",
        "வர முடியும்",
        "வருவேன்",
    )

    PREPAID_PHRASES: ClassVar[tuple[str, ...]] = (
        "prepaid",
        "online payment",
        "pay online",
        "online la pay",
        "online payment panren",
        "முன்பணம்",
        "ஆன்லைனில் பணம்",
        "ऑनलाइन पेमेंट",
        "प्रीपेड",
        "online payment karunga",
        "online payment karungi",
    )

    WANTS_DELIVERY_PHRASES: ClassVar[tuple[str, ...]] = (
        "want delivery",
        "need delivery",
        "i want the order",
        "please deliver",
        "deliver it",
        "delivery venum",
        "order venum",
        "delivery வேண்டும்",
        "வேண்டும்",
        "டெலிவரி வேண்டும்",
        "डिलीवरी चाहिए",
        "ऑर्डर चाहिए",
        "mujhe delivery chahiye",
        "order chahiye",
    )

    REFUSES_DELIVERY_PHRASES: ClassVar[tuple[str, ...]] = (
        "refuse",
        "don't want",
        "do not want",
        "dont want",
        "cancel",
        "delivery venam",
        "order venam",
        "வேண்டாம்",
        "டெலிவரி வேண்டாம்",
        "ரத்து செய்யுங்கள்",
        "डिलीवरी नहीं चाहिए",
        "ऑर्डर नहीं चाहिए",
        "nahi chahiye",
        "nahin chahiye",
        "cancel kar do",
    )

    @staticmethod
    def _clean(value: str) -> str:
        return value.strip().strip(".,; ")

    @staticmethod
    def _contains_any(
        text: str,
        phrases: tuple[str, ...],
    ) -> bool:
        return any(phrase in text for phrase in phrases)

    @classmethod
    def _extract_slot(cls, text: str) -> str | None:
        normalized = text.lower()

        for slot, aliases in cls.SLOT_ALIASES.items():
            if cls._contains_any(normalized, aliases):
                return slot

        return None

    @classmethod
    def _extract_schedule(cls, text: str) -> dict[str, str]:
        parts = [cls._clean(part) for part in text.split(",")]

        details: dict[str, str] = {}

        if parts and parts[0]:
            details["delivery_date"] = parts[0]

        if len(parts) > 1:
            slot = cls._extract_slot(parts[1])

            details["delivery_slot"] = slot if slot else parts[1].lower()

        return details

    @classmethod
    def collect(
        cls,
        conversation: ConversationSchema,
        message: str,
    ) -> dict[str, str]:
        """Extract structured details without modifying the conversation."""

        text = message.strip()
        normalized = text.lower()

        if not text:
            return {}

        details: dict[str, str] = {}

        if conversation.reason_code == NDRReasonCode.CUSTOMER_NOT_REACHABLE:
            existing_availability = (
                conversation.collected_details.get("availability", "")
                .strip()
                .lower()
            )

            if cls._contains_any(normalized, cls.UNAVAILABLE_PHRASES):
                details["availability"] = "unavailable"

            elif cls._contains_any(normalized, cls.AVAILABLE_PHRASES):
                details["availability"] = "available"

            availability = details.get("availability", existing_availability)

            slot = cls._extract_slot(normalized)

            if slot:
                details["delivery_slot"] = slot

            # Unavailable customers must explicitly provide a new date.
            if availability == "unavailable":
                date_match = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)

                if date_match:
                    details["delivery_date"] = date_match.group(0)

        elif conversation.reason_code == NDRReasonCode.FUTURE_DELIVERY_REQUESTED:
            details.update(cls._extract_schedule(text))

        elif conversation.reason_code == NDRReasonCode.ADDRESS_ISSUE:
            parts = [cls._clean(part) for part in text.split(",")]

            fields = ("line1", "landmark", "city", "pincode")

            for field, value in zip(fields, parts):
                if value:
                    details[field] = value

        elif conversation.reason_code == NDRReasonCode.CUSTOMER_REFUSED:
            existing_intent = (
                conversation.collected_details.get(
                    "delivery_intent",
                    "",
                )
                .strip()
                .lower()
            )

            if existing_intent == "wants_delivery":
                details.update(cls._extract_schedule(text))

            else:
                parts = text.split(",", maxsplit=1)

                if len(parts) > 1:
                    reason = cls._clean(parts[0])
                    intent_text = parts[1].strip().lower()
                else:
                    reason = ""
                    intent_text = normalized

                if reason:
                    details["refusal_reason"] = reason

                if cls._contains_any(
                    intent_text,
                    cls.WANTS_DELIVERY_PHRASES,
                ):
                    details["delivery_intent"] = "wants_delivery"

                elif cls._contains_any(
                    intent_text,
                    cls.REFUSES_DELIVERY_PHRASES,
                ):
                    details["delivery_intent"] = "refuses_delivery"

        elif (
            conversation.reason_code == NDRReasonCode.COD_NOT_READY
            and cls._contains_any(
                normalized,
                cls.PREPAID_PHRASES,
            )
        ):
            details["payment_readiness"] = "prefers_prepaid"

        return details
