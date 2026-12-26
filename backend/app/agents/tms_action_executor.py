from collections.abc import Callable
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.agents.conversation_state_machine import ConversationStateMachine
from app.models.conversation import (
    ConversationState,
    NDRReasonCode,
    ResolutionAction,
)
from app.schemas.conversation import ConversationSchema
from app.services.shipment_service import ShipmentService

IST = ZoneInfo("Asia/Kolkata")


class TMSActionExecutor:
    """Executes customer-confirmed shipment resolutions through the TMS."""

    def __init__(
        self,
        shipment_service: ShipmentService,
        today_provider: Callable[[], date] | None = None,
    ) -> None:
        self.shipment_service = shipment_service
        self.today_provider = today_provider or (lambda: datetime.now(IST).date())

    @staticmethod
    def _required_detail(
        conversation: ConversationSchema,
        field: str,
    ) -> str:
        """Retrieve a required detail or reject incomplete execution data."""

        value = conversation.collected_details.get(field, "").strip()

        if not value:
            raise ValueError(f"Required conversation detail is missing: {field}")

        return value

    @staticmethod
    def _idempotency_key(
        conversation: ConversationSchema,
    ) -> str:
        """Create a stable key for this conversation's selected action."""

        return f"ndr-rescue:{conversation.conversation_id}:{conversation.action.value}"

    def _default_reattempt_date(self) -> date:
        """Choose the earliest permitted date, excluding Sunday."""

        selected_date = self.today_provider()

        if selected_date.weekday() == 6:
            selected_date += timedelta(days=1)

        return selected_date

    async def execute(
        self,
        conversation: ConversationSchema,
    ) -> ConversationSchema:
        """Execute a confirmed resolution and return the updated conversation.

        The conversation is transitioned to RESOLVED only after the
        ShipmentService operation returns successfully.

        Exceptions are intentionally propagated. If the TMS outcome is
        uncertain, callers must retain and reuse the same idempotency key.
        """

        if conversation.state != ConversationState.ACTION_PENDING:
            raise ValueError("TMS execution requires ACTION_PENDING state")

        if not conversation.customer_confirmed:
            raise ValueError("Explicit customer confirmation is required")

        if conversation.customer_opted_out:
            raise ValueError(
                "Opted-out customers cannot have shipment actions executed"
            )

        if conversation.action == ResolutionAction.NONE:
            raise ValueError("No resolution action has been selected")

        awb = conversation.awb
        key = self._idempotency_key(conversation)

        if conversation.action == ResolutionAction.REATTEMPT:
            if conversation.reason_code == NDRReasonCode.CUSTOMER_NOT_REACHABLE:
                saved_date = conversation.collected_details.get(
                    "delivery_date",
                    "",
                ).strip()

                delivery_date = (
                    date.fromisoformat(saved_date)
                    if saved_date
                    else self._default_reattempt_date()
                )

                slot = self._required_detail(
                    conversation,
                    "delivery_slot",
                )
            else:
                delivery_date = date.fromisoformat(
                    self._required_detail(
                        conversation,
                        "delivery_date",
                    )
                )
                slot = self._required_detail(
                    conversation,
                    "delivery_slot",
                )

            note = (
                f"Customer confirmed delivery reattempt. "
                f"NDR reason: {conversation.reason_code.value}"
            )

            await self.shipment_service.reattempt(
                awb=awb,
                delivery_date=delivery_date,
                slot=slot,  # type: ignore[arg-type]
                note=note,
                idempotency_key=key,
            )

        elif conversation.action == ResolutionAction.UPDATE_ADDRESS:
            await self.shipment_service.update_address(
                awb=awb,
                line1=self._required_detail(conversation, "line1"),
                landmark=self._required_detail(conversation, "landmark"),
                city=self._required_detail(conversation, "city"),
                pincode=self._required_detail(conversation, "pincode"),
                idempotency_key=key,
            )

        elif conversation.action == ResolutionAction.CHANGE_PAYMENT_MODE:
            await self.shipment_service.change_payment_mode(
                awb=awb,
                idempotency_key=key,
            )

        elif conversation.action == ResolutionAction.MARK_RTO:
            await self.shipment_service.mark_rto(
                awb=awb,
                reason=self._required_detail(
                    conversation,
                    "refusal_reason",
                ),
                idempotency_key=key,
            )

        else:
            raise ValueError(
                f"Unsupported resolution action: {conversation.action.value}"
            )

        return ConversationStateMachine.transition(
            conversation,
            ConversationState.RESOLVED,
        )
