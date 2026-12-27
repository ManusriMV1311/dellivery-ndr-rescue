from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.models.conversation import (
    NDRReasonCode,
    ResolutionAction,
)
from app.schemas.conversation import ConversationSchema

IST = ZoneInfo("Asia/Kolkata")

VALID_DELIVERY_SLOTS = {
    "morning",
    "afternoon",
    "evening",
}

VALID_AVAILABILITY_VALUES = {
    "available",
    "unavailable",
}

VALID_DELIVERY_INTENTS = {
    "wants_delivery",
    "refuses_delivery",
}

VALID_PAYMENT_READINESS_VALUES = {
    "prefers_prepaid",
}


@dataclass(frozen=True)
class WorkflowDefinition:
    """Defines the information required for an NDR resolution."""

    required_details: tuple[str, ...]


WORKFLOW_DEFINITIONS: dict[NDRReasonCode, WorkflowDefinition] = {
    NDRReasonCode.CUSTOMER_NOT_REACHABLE: WorkflowDefinition(
        required_details=("availability", "delivery_slot"),
    ),
    NDRReasonCode.ADDRESS_ISSUE: WorkflowDefinition(
        required_details=("line1", "landmark", "city", "pincode"),
    ),
    NDRReasonCode.FUTURE_DELIVERY_REQUESTED: WorkflowDefinition(
        required_details=("delivery_date", "delivery_slot"),
    ),
    NDRReasonCode.CUSTOMER_REFUSED: WorkflowDefinition(
        required_details=("refusal_reason", "delivery_intent"),
    ),
    NDRReasonCode.COD_NOT_READY: WorkflowDefinition(
        required_details=("payment_readiness",),
    ),
}


@dataclass(frozen=True)
class WorkflowEvaluation:
    """Result of evaluating an NDR conversation."""

    missing_details: tuple[str, ...]
    invalid_details: tuple[str, ...]
    eligible_actions: tuple[ResolutionAction, ...]

    @property
    def ready_for_resolution(self) -> bool:
        return (
            not self.missing_details
            and not self.invalid_details
            and bool(self.eligible_actions)
        )


class NDRWorkflowEngine:
    """Evaluates reason-specific NDR resolution requirements."""

    def __init__(
        self,
        today_provider: Callable[[], date] | None = None,
    ) -> None:
        self.today_provider = today_provider or (lambda: datetime.now(IST).date())

    def evaluate(
        self,
        conversation: ConversationSchema,
    ) -> WorkflowEvaluation:
        """Validate details and determine eligible resolution actions."""

        definition = WORKFLOW_DEFINITIONS[conversation.reason_code]
        details = conversation.collected_details

        required_details = list(definition.required_details)

        # Unavailable customers must provide another delivery date and slot.
        if (
            conversation.reason_code == NDRReasonCode.CUSTOMER_NOT_REACHABLE
            and details.get("availability", "").strip().lower() == "unavailable"
        ):
            required_details.extend(("delivery_date", "delivery_slot"))

        # Customers who change their refusal to a delivery request
        # must provide a valid delivery date and slot.
        if (
            conversation.reason_code == NDRReasonCode.CUSTOMER_REFUSED
            and details.get("delivery_intent", "").strip().lower() == "wants_delivery"
        ):
            required_details.extend(("delivery_date", "delivery_slot"))

        missing_details = tuple(
            field for field in required_details
            if not details.get(field, "").strip()
        )

        invalid_details: list[str] = []

        if conversation.reason_code == NDRReasonCode.CUSTOMER_NOT_REACHABLE:
            availability = details.get("availability", "").strip().lower()

            if availability and availability not in VALID_AVAILABILITY_VALUES:
                invalid_details.append("availability")

        if conversation.reason_code in {
            NDRReasonCode.CUSTOMER_NOT_REACHABLE,
            NDRReasonCode.FUTURE_DELIVERY_REQUESTED,
        } or (
            conversation.reason_code == NDRReasonCode.CUSTOMER_REFUSED
            and details.get("delivery_intent", "").strip().lower() == "wants_delivery"
        ):
            slot = details.get("delivery_slot", "").strip().lower()

            if slot and slot not in VALID_DELIVERY_SLOTS:
                invalid_details.append("delivery_slot")

        if conversation.reason_code == NDRReasonCode.ADDRESS_ISSUE:
            pincode = details.get("pincode", "").strip()

            if pincode and (not pincode.isdigit() or len(pincode) != 6):
                invalid_details.append("pincode")

        requires_date_validation = (
            conversation.reason_code == NDRReasonCode.FUTURE_DELIVERY_REQUESTED
            or (
                conversation.reason_code == NDRReasonCode.CUSTOMER_NOT_REACHABLE
                and details.get("availability", "").strip().lower() == "unavailable"
            )
            or (
                conversation.reason_code == NDRReasonCode.CUSTOMER_REFUSED
                and details.get("delivery_intent", "").strip().lower() == "wants_delivery"
            )
        )

        if requires_date_validation:
            delivery_date = details.get("delivery_date", "").strip()

            if delivery_date:
                try:
                    parsed_date = date.fromisoformat(delivery_date)
                except ValueError:
                    invalid_details.append("delivery_date")
                else:
                    today = self.today_provider()

                    if (
                        not today <= parsed_date <= today + timedelta(days=3)
                        or parsed_date.weekday() == 6
                    ):
                        invalid_details.append("delivery_date")

        if conversation.reason_code == NDRReasonCode.CUSTOMER_REFUSED:
            intent = details.get("delivery_intent", "").strip().lower()

            if intent and intent not in VALID_DELIVERY_INTENTS:
                invalid_details.append("delivery_intent")

        if conversation.reason_code == NDRReasonCode.COD_NOT_READY:
            readiness = details.get("payment_readiness", "").strip().lower()

            if readiness and readiness not in VALID_PAYMENT_READINESS_VALUES:
                invalid_details.append("payment_readiness")

        eligible_actions: tuple[ResolutionAction, ...] = ()

        if not missing_details and not invalid_details:
            if conversation.reason_code in {
                NDRReasonCode.CUSTOMER_NOT_REACHABLE,
                NDRReasonCode.FUTURE_DELIVERY_REQUESTED,
            }:
                eligible_actions = (ResolutionAction.REATTEMPT,)

            elif conversation.reason_code == NDRReasonCode.ADDRESS_ISSUE:
                eligible_actions = (ResolutionAction.UPDATE_ADDRESS,)

            elif conversation.reason_code == NDRReasonCode.CUSTOMER_REFUSED:
                intent = details["delivery_intent"].strip().lower()

                if intent == "wants_delivery":
                    eligible_actions = (ResolutionAction.REATTEMPT,)
                elif intent == "refuses_delivery":
                    eligible_actions = (ResolutionAction.MARK_RTO,)

            elif conversation.reason_code == NDRReasonCode.COD_NOT_READY:
                readiness = details["payment_readiness"].strip().lower()

                if readiness == "prefers_prepaid":
                    eligible_actions = (ResolutionAction.CHANGE_PAYMENT_MODE,)

        return WorkflowEvaluation(
            missing_details=missing_details,
            invalid_details=tuple(invalid_details),
            eligible_actions=eligible_actions,
        )
