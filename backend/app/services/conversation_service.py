from datetime import UTC, datetime, timedelta

from app.agents.conversation_state_machine import ConversationStateMachine
from app.agents.customer_message_handler import CustomerMessageHandler
from app.agents.detail_collector import CustomerDetailCollector
from app.agents.ndr_workflow_engine import NDRWorkflowEngine
from app.models.conversation import (
    ConversationState,
    CustomerLanguage,
    NDRReasonCode,
    ResolutionAction,
)
from app.schemas.conversation import ConversationSchema


class ConversationService:
    """Coordinate customer messages and multilingual NDR responses."""

    def __init__(
        self,
        workflow_engine: NDRWorkflowEngine | None = None,
    ) -> None:
        self.workflow_engine = workflow_engine or NDRWorkflowEngine()

    @staticmethod
    def _copy(
        conversation: ConversationSchema,
        **updates: object,
    ) -> ConversationSchema:
        data = conversation.model_dump()
        data.update(updates)
        return ConversationSchema.model_validate(data)

    @staticmethod
    def _response(
        conversation: ConversationSchema,
        key: str,
        **values: str,
    ) -> str:
        """Return a customer-facing response in the stored language."""

        language = conversation.language

        if language == CustomerLanguage.HINDI:
            templates = {
                "opted_out": (
                    "आपको डिलीवरी नोटिफिकेशन से हटा दिया गया है। "
                    "अब आपको कोई और संदेश नहीं भेजा जाएगा।"
                ),
                "confirmed": "आपकी पुष्टि प्राप्त हो गई है।",
                "cancelled": (
                    "पहले सुझाई गई कार्रवाई रद्द कर दी गई है। "
                    "कृपया बताएं कि क्या बदलाव करना है ताकि "
                    "हम दूसरा समाधान ढूंढ सकें।"
                ),
                "confirm": ("कृपया कार्रवाई की पुष्टि के लिए YES या रद्द करने के लिए NO लिखें।"),
                "invalid": ("कुछ जानकारी सही नहीं है: {fields}। कृपया सही जानकारी दें।"),
                "missing": ("कृपया ये जानकारी दें: {fields}।"),
                "manual_review": (
                    "हम उपयुक्त डिलीवरी समाधान तय नहीं कर सके। "
                    "आपके अनुरोध की मैन्युअल जांच आवश्यक है।"
                ),
                "proposed": (
                    "सुझाया गया समाधान: {action}। "
                    "पुष्टि के लिए YES या रद्द करने के लिए NO लिखें।"
                ),
                "inactive": "यह बातचीत अब सक्रिय नहीं है।",
            }

        elif language == CustomerLanguage.HINGLISH:
            templates = {
                "opted_out": (
                    "Aapko delivery notifications se opt out kar diya gaya hai. "
                    "Ab aapko koi aur message nahi bheja jayega."
                ),
                "confirmed": "Aapki confirmation receive ho gayi hai.",
                "cancelled": (
                    "Pehle proposed action cancel kar diya gaya hai. "
                    "Please batayein kya change karna hai, "
                    "taaki hum doosra resolution find kar sakein."
                ),
                "confirm": (
                    "Action confirm karne ke liye YES aur cancel "
                    "karne ke liye NO reply karein."
                ),
                "invalid": (
                    "Kuch details invalid hain: {fields}. "
                    "Please correct information provide karein."
                ),
                "missing": ("Please ye details provide karein: {fields}."),
                "manual_review": (
                    "Hum suitable delivery resolution decide nahi kar paaye. "
                    "Aapki request manual review ke liye bheji jayegi."
                ),
                "proposed": (
                    "Proposed resolution: {action}. "
                    "Confirm karne ke liye YES ya cancel karne ke liye NO reply karein."
                ),
                "inactive": "Ye conversation ab active nahi hai.",
            }

        elif language == CustomerLanguage.TAMIL:
            templates = {
                "opted_out": (
                    "டெலிவரி அறிவிப்புகளிலிருந்து நீங்கள் விலகிவிட்டீர்கள். "
                    "இனி உங்களுக்கு வேறு செய்திகள் அனுப்பப்படாது."
                ),
                "confirmed": "உங்கள் உறுதிப்படுத்தல் பெறப்பட்டது.",
                "cancelled": (
                    "முன்மொழியப்பட்ட நடவடிக்கை ரத்து செய்யப்பட்டது. "
                    "என்ன மாற்றம் தேவை என்பதைத் தெரிவிக்கவும். "
                    "மாற்றுத் தீர்வைக் கண்டறிய உதவுகிறோம்."
                ),
                "confirm": (
                    "நடவடிக்கையை உறுதிப்படுத்த YES என்றும் ரத்து செய்ய NO என்றும் பதிலளிக்கவும்."
                ),
                "invalid": ("சில விவரங்கள் தவறாக உள்ளன: {fields}. சரியான விவரங்களை வழங்கவும்."),
                "missing": ("தயவுசெய்து பின்வரும் விவரங்களை வழங்கவும்: {fields}."),
                "manual_review": (
                    "பொருத்தமான டெலிவரி தீர்வைக் கண்டறிய முடியவில்லை. "
                    "உங்கள் கோரிக்கை கைமுறையாக பரிசீலிக்கப்பட வேண்டும்."
                ),
                "proposed": (
                    "பரிந்துரைக்கப்பட்ட தீர்வு: {action}. "
                    "உறுதிப்படுத்த YES அல்லது ரத்து செய்ய NO எனப் பதிலளிக்கவும்."
                ),
                "inactive": "இந்த உரையாடல் தற்போது செயலில் இல்லை.",
            }

        else:
            templates = {
                "opted_out": (
                    "You have been opted out of delivery notifications. "
                    "No further messages will be sent."
                ),
                "confirmed": "Your confirmation has been received.",
                "cancelled": (
                    "The proposed action was cancelled. "
                    "Please tell us what needs to be changed "
                    "so we can find another resolution."
                ),
                "confirm": (
                    "Please reply YES to confirm the proposed action "
                    "or NO to cancel it."
                ),
                "invalid": (
                    "Some details are invalid: {fields}. "
                    "Please provide the corrected information."
                ),
                "missing": ("Please provide the following details: {fields}."),
                "manual_review": (
                    "We could not determine a suitable delivery resolution. "
                    "Your request needs manual review."
                ),
                "proposed": (
                    "Proposed resolution: {action}. "
                    "Please reply YES to confirm or NO to cancel."
                ),
                "inactive": "This conversation is no longer active.",
            }

        response = templates[key].format(**values)

        if key == "proposed" and values.get("schedule"):
            response = f"{response}{values['schedule']}"

        return response

    def process_message(
        self,
        conversation: ConversationSchema,
        message: str,
    ) -> tuple[ConversationSchema, str]:
        """Process a customer message and return a localized response."""

        previous_state = conversation.state

        updated = CustomerMessageHandler.process_message(
            conversation,
            message,
        )

        # STOP always takes priority over workflow processing.
        if updated.customer_opted_out:
            return updated, self._response(updated, "opted_out")

        # Customer confirmed the proposed action.
        if updated.state == ConversationState.ACTION_PENDING:
            return updated, self._response(updated, "confirmed")

        # Customer rejected the proposed action.
        if (
            previous_state == ConversationState.AWAITING_CONFIRMATION
            and updated.state == ConversationState.COLLECTING_DETAILS
        ):
            updated = self._copy(
                updated,
                action=ResolutionAction.NONE,
                customer_confirmed=False,
                updated_at=datetime.now(UTC),
            )

            return updated, self._response(updated, "cancelled")

        # Customer has not provided a clear YES or NO.
        if updated.state == ConversationState.AWAITING_CONFIRMATION:
            return updated, self._response(updated, "confirm")

        # Do not process messages for completed conversations.
        if updated.state in {
            ConversationState.RESOLVED,
            ConversationState.ESCALATED,
            ConversationState.CLOSED,
        }:
            return updated, self._response(updated, "inactive")

        if updated.state == ConversationState.AWAITING_CUSTOMER:
            updated = ConversationStateMachine.transition(
                updated,
                ConversationState.COLLECTING_DETAILS,
            )

        # Extract structured information from the customer message.
        collected = CustomerDetailCollector.collect(
            updated,
            message,
        )

        existing_details = dict(updated.collected_details)

        previous_availability = (
            existing_details.get("availability", "").strip().lower()
        )
        new_availability = (
            collected.get("availability", "").strip().lower()
        )

        # Remove obsolete scheduling details when availability changes
        # from unavailable to available.
        if (
            updated.reason_code == NDRReasonCode.CUSTOMER_NOT_REACHABLE
            and previous_availability == "unavailable"
            and new_availability == "available"
        ):
            existing_details.pop("delivery_date", None)
            existing_details.pop("delivery_slot", None)

        merged_details = {
            **existing_details,
            **collected,
        }

        updated = self._copy(
            updated,
            collected_details=merged_details,
            updated_at=datetime.now(UTC),
        )

        # Evaluate whether sufficient valid information is available.
        evaluation = self.workflow_engine.evaluate(updated)

        if evaluation.invalid_details:
            fields = ", ".join(evaluation.invalid_details)

            return updated, self._response(
                updated,
                "invalid",
                fields=fields,
            )

        if evaluation.missing_details:
            fields = ", ".join(evaluation.missing_details)

            return updated, self._response(
                updated,
                "missing",
                fields=fields,
            )

        if not evaluation.eligible_actions:
            return updated, self._response(updated, "manual_review")

        action = evaluation.eligible_actions[0]

        # Available customers retain the existing default-date behavior.
        # Unavailable customers must provide their own valid future date.
        if (
            action == ResolutionAction.REATTEMPT
            and updated.reason_code == NDRReasonCode.CUSTOMER_NOT_REACHABLE
            and updated.collected_details.get("availability", "").strip().lower()
            == "available"
            and not updated.collected_details.get("delivery_date")
        ):
            delivery_date = self.workflow_engine.today_provider()

            if delivery_date.weekday() == 6:
                delivery_date += timedelta(days=1)

            merged_details["delivery_date"] = delivery_date.isoformat()

            updated = self._copy(
                updated,
                collected_details=merged_details,
            )

        # Prepare the proposed action for explicit customer confirmation.
        updated = self._copy(
            updated,
            action=action,
            customer_confirmed=False,
        )

        updated = ConversationStateMachine.transition(
            updated,
            ConversationState.AWAITING_CONFIRMATION,
        )

        schedule = ""

        if action == ResolutionAction.REATTEMPT:
            delivery_date = updated.collected_details.get("delivery_date", "")
            delivery_slot = updated.collected_details.get("delivery_slot", "")
            schedule = (
                f" Delivery date: {delivery_date}; delivery slot: {delivery_slot}."
            )

        return updated, self._response(
            updated,
            "proposed",
            action=action.value,
            schedule=schedule,
        )
