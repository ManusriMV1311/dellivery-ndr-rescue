from fastapi import APIRouter, HTTPException, Request, status

from app.agents.conversation_orchestrator import (
    ConversationOrchestrator,
    UnsupportedNDRReasonError,
)
from app.agents.customer_message_handler import CustomerMessageHandler
from app.agents.ndr_workflow_engine import NDRWorkflowEngine
from app.agents.tms_action_executor import TMSActionExecutor
from app.integrations.gemini_extractor import GeminiExtractor
from app.integrations.tms_client import TMSClient
from app.models.conversation import (
    ConversationState,
    CustomerLanguage,
    MessageRole,
    NDRReasonCode,
)
from app.schemas.conversation import ConversationMessage
from app.schemas.eval_api import (
    ConversationMessageResponse,
    CustomerMessageRequest,
    CustomerMessageResponse,
    StartConversationRequest,
    StartConversationResponse,
)
from app.services.conversation_repository import (
    ConversationNotFoundError,
    InMemoryConversationRepository,
)
from app.services.conversation_service import ConversationService
from app.services.ndr_service import NDRService
from app.services.shipment_service import ShipmentService

router = APIRouter(prefix="/api/eval", tags=["Evaluation"])


def _localized_message(
    language: CustomerLanguage,
    message_key: str,
    reason_code: NDRReasonCode | None = None,
) -> str:
    """Return a customer-facing message in the stored language."""

    messages = {
        CustomerLanguage.ENGLISH: {
            "CUSTOMER_NOT_REACHABLE": (
                "Hello! We attempted to deliver your order but could not "
                "reach you. Are you available to receive the delivery?"
            ),
            "ADDRESS_ISSUE": (
                "Hello! We could not complete your delivery because of an "
                "address issue. Please share your corrected delivery address."
            ),
            "FUTURE_DELIVERY_REQUESTED": (
                "Hello! We understand that you requested delivery at a later "
                "date. Please share your preferred delivery date and time slot."
            ),
            "CUSTOMER_REFUSED": (
                "Hello! We could not complete your delivery. Would you still "
                "like to receive this order?"
            ),
            "COD_NOT_READY": (
                "Hello! Your order could not be delivered because the COD "
                "payment was not ready. Would you prefer to switch to prepaid?"
            ),
            "success": (
                "Your request has been successfully processed. "
                "Your delivery resolution is confirmed."
            ),
            "pending_opt_out": (
                "You have been opted out of further notifications. "
                "Your pending delivery action was not executed."
            ),
            "pending_retry": (
                "Your previously confirmed request is still pending. "
                "Reply YES to retry processing or STOP to opt out."
            ),
        },
        CustomerLanguage.HINDI: {
            "CUSTOMER_NOT_REACHABLE": (
                "नमस्ते! हम आपका ऑर्डर डिलीवर करने आए थे, "
                "लेकिन आपसे संपर्क नहीं हो पाया। "
                "क्या आप डिलीवरी लेने के लिए उपलब्ध हैं?"
            ),
            "ADDRESS_ISSUE": (
                "नमस्ते! पते में समस्या के कारण आपका ऑर्डर डिलीवर नहीं हो सका। "
                "कृपया अपना सही डिलीवरी पता साझा करें।"
            ),
            "FUTURE_DELIVERY_REQUESTED": (
                "नमस्ते! आपने बाद में डिलीवरी का अनुरोध किया था। "
                "कृपया अपनी पसंदीदा तारीख और समय बताएं।"
            ),
            "CUSTOMER_REFUSED": (
                "नमस्ते! आपका ऑर्डर डिलीवर नहीं हो सका। "
                "क्या आप अभी भी यह ऑर्डर प्राप्त करना चाहते हैं?"
            ),
            "COD_NOT_READY": (
                "नमस्ते! COD भुगतान तैयार न होने के कारण आपका ऑर्डर डिलीवर "
                "नहीं हो सका। क्या आप ऑनलाइन भुगतान करना चाहेंगे?"
            ),
            "success": (
                "आपका अनुरोध सफलतापूर्वक पूरा हो गया है। "
                "आपकी डिलीवरी संबंधी कार्रवाई की पुष्टि हो गई है।"
            ),
            "pending_opt_out": (
                "आपने आगे के नोटिफिकेशन बंद कर दिए हैं। आपकी लंबित डिलीवरी कार्रवाई नहीं की गई।"
            ),
            "pending_retry": (
                "आपका पहले से पुष्टि किया गया अनुरोध अभी लंबित है। "
                "दोबारा प्रयास के लिए YES या नोटिफिकेशन बंद करने के लिए STOP लिखें।"
            ),
        },
        CustomerLanguage.HINGLISH: {
            "CUSTOMER_NOT_REACHABLE": (
                "Hello! Hum aapka order deliver karne aaye the, "
                "lekin aapse contact nahi ho paya. "
                "Kya aap delivery receive karne ke liye available hain?"
            ),
            "ADDRESS_ISSUE": (
                "Hello! Address issue ki wajah se delivery complete nahi hui. "
                "Please apna correct delivery address share karein."
            ),
            "FUTURE_DELIVERY_REQUESTED": (
                "Hello! Aapne delivery baad mein karne ko kaha tha. "
                "Please apni preferred delivery date aur time slot batayein."
            ),
            "CUSTOMER_REFUSED": (
                "Hello! Aapka order deliver nahi ho paya. "
                "Kya aap abhi bhi order receive karna chahte hain?"
            ),
            "COD_NOT_READY": (
                "Hello! COD payment ready nahi hone ki wajah se order deliver "
                "nahi ho paya. Kya aap prepaid payment prefer karenge?"
            ),
            "success": (
                "Aapki request successfully process ho gayi hai. "
                "Aapki delivery resolution confirm ho gayi hai."
            ),
            "pending_opt_out": (
                "Aapne further notifications se opt out kar liya hai. "
                "Aapka pending delivery action execute nahi kiya gaya."
            ),
            "pending_retry": (
                "Aapki previously confirmed request abhi pending hai. "
                "Retry karne ke liye YES ya opt out karne ke liye STOP reply karein."
            ),
        },
        CustomerLanguage.TAMIL: {
            "CUSTOMER_NOT_REACHABLE": (
                "வணக்கம்! உங்கள் ஆர்டரை டெலிவரி செய்ய வந்தபோது "
                "உங்களைத் தொடர்புகொள்ள முடியவில்லை. "
                "டெலிவரியைப் பெற நீங்கள் தயாராக உள்ளீர்களா?"
            ),
            "ADDRESS_ISSUE": (
                "வணக்கம்! முகவரியில் ஏற்பட்ட சிக்கலால் உங்கள் ஆர்டரை "
                "டெலிவரி செய்ய முடியவில்லை. சரியான முகவரியைப் பகிரவும்."
            ),
            "FUTURE_DELIVERY_REQUESTED": (
                "வணக்கம்! நீங்கள் டெலிவரியை வேறு நாளில் பெற விரும்புகிறீர்கள். "
                "விருப்பமான தேதியையும் நேரத்தையும் தெரிவிக்கவும்."
            ),
            "CUSTOMER_REFUSED": (
                "வணக்கம்! உங்கள் ஆர்டரை டெலிவரி செய்ய முடியவில்லை. "
                "இன்னும் இந்த ஆர்டரைப் பெற விரும்புகிறீர்களா?"
            ),
            "COD_NOT_READY": (
                "வணக்கம்! COD பணம் தயாராக இல்லாததால் உங்கள் ஆர்டரை "
                "டெலிவரி செய்ய முடியவில்லை. ஆன்லைனில் பணம் செலுத்த விரும்புகிறீர்களா?"
            ),
            "success": (
                "உங்கள் கோரிக்கை வெற்றிகரமாக செயல்படுத்தப்பட்டது. "
                "உங்கள் டெலிவரி நடவடிக்கை உறுதிப்படுத்தப்பட்டது."
            ),
            "pending_opt_out": (
                "இனி அறிவிப்புகளைப் பெற வேண்டாம் எனத் தேர்வு செய்துள்ளீர்கள். "
                "நிலுவையில் உள்ள டெலிவரி நடவடிக்கை செயல்படுத்தப்படவில்லை."
            ),
            "pending_retry": (
                "நீங்கள் ஏற்கனவே உறுதிப்படுத்திய கோரிக்கை இன்னும் நிலுவையில் உள்ளது. "
                "மீண்டும் முயற்சிக்க YES அல்லது விலக STOP எனப் பதிலளிக்கவும்."
            ),
        },
    }

    selected_language = language if language in messages else CustomerLanguage.ENGLISH

    if message_key == "initial":
        if reason_code is None:
            raise ValueError("Reason code is required for initial messages")

        return messages[selected_language][reason_code.value]

    return messages[selected_language][message_key]


def _get_repository(request: Request) -> InMemoryConversationRepository:
    return request.app.state.conversation_repository


@router.post(
    "/conversations",
    response_model=StartConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def start_conversation(
    payload: StartConversationRequest,
    request: Request,
) -> StartConversationResponse:
    """Start a conversation for an existing open NDR record."""

    tms_client = TMSClient(api_key=payload.tms_api_key)

    try:
        ndr_service = NDRService(tms_client)
        record = await ndr_service.find_by_awb(payload.awb)

        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No NDR record found for the supplied AWB",
            )

        repository = _get_repository(request)
        orchestrator = ConversationOrchestrator(repository)

        try:
            conversation = orchestrator.create_from_ndr(record)
        except UnsupportedNDRReasonError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc

        request.app.state.conversation_api_keys[conversation.conversation_id] = (
            payload.tms_api_key
        )

        initial_message = _localized_message(
            conversation.language,
            "initial",
            conversation.reason_code,
        )

        conversation = repository.get(conversation.conversation_id)
        conversation = conversation.model_copy(
            update={
                "messages": [
                    *conversation.messages,
                    ConversationMessage(
                        role=MessageRole.ASSISTANT,
                        text=initial_message,
                    ),
                ]
            }
        )
        repository.update(conversation)

        return StartConversationResponse(
            conversation_id=conversation.conversation_id,
            messages=[ConversationMessageResponse(text=initial_message)],
        )

    finally:
        await tms_client.close()


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=CustomerMessageResponse,
)
async def process_customer_message(
    conversation_id: str,
    payload: CustomerMessageRequest,
    request: Request,
) -> CustomerMessageResponse:
    """Process a customer reply and execute confirmed TMS actions."""

    repository = _get_repository(request)

    try:
        conversation = repository.get(conversation_id)
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        ) from exc

    try:
        conversation_service = ConversationService(workflow_engine=NDRWorkflowEngine())

        # STOP and confirmation messages bypass AI completely.
        normalized_message = CustomerMessageHandler._normalize(payload.text)

        should_use_ai = (
            conversation.state
            not in {
                ConversationState.AWAITING_CONFIRMATION,
                ConversationState.ACTION_PENDING,
                ConversationState.RESOLVED,
                ConversationState.ESCALATED,
                ConversationState.OPTED_OUT,
                ConversationState.CLOSED,
            }
            and normalized_message not in CustomerMessageHandler.STOP_RESPONSES
        )

        if should_use_ai:
            extractor = GeminiExtractor()
            ai_details = await extractor.extract(conversation, payload.text)

            if ai_details:
                # AI may fill missing details but must not overwrite
                # information already collected from the customer.
                merged_details = dict(conversation.collected_details)

                previous_availability = (
                    merged_details.get("availability", "").strip().lower()
                )
                extracted_availability = (
                    ai_details.get("availability", "").strip().lower()
                )

                # Allow an explicit unavailable-to-available correction.
                # Old scheduling details must not carry into the new state.
                if (
                    conversation.reason_code
                    == NDRReasonCode.CUSTOMER_NOT_REACHABLE
                    and previous_availability == "unavailable"
                    and extracted_availability == "available"
                ):
                    merged_details.pop("delivery_date", None)
                    merged_details.pop("delivery_slot", None)
                    merged_details["availability"] = "available"

                for key, value in ai_details.items():
                    existing_value = merged_details.get(key)

                    if existing_value is None or (
                        isinstance(existing_value, str)
                        and not existing_value.strip()
                    ):
                        merged_details[key] = value

                conversation = conversation.model_copy(
                    update={"collected_details": merged_details}
                )

        updated, reply = conversation_service.process_message(
            conversation,
            payload.text,
        )

        repository.update(updated)

        if (
            updated.state == ConversationState.ACTION_PENDING
            and not updated.customer_opted_out
            and CustomerMessageHandler._normalize(payload.text)
            in CustomerMessageHandler.AFFIRMATIVE_RESPONSES
        ):
            api_key = request.app.state.conversation_api_keys.get(conversation_id)

            if not api_key:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="TMS credentials are unavailable for this conversation",
                )

            tms_client = TMSClient(api_key=api_key)

            try:
                shipment_service = ShipmentService(tms_client)
                executor = TMSActionExecutor(shipment_service)

                resolved = await executor.execute(updated)
                repository.update(resolved)

                reply = _localized_message(
                    updated.language,
                    "success",
                )

            except Exception as exc:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=(
                        "The TMS action could not be confirmed. "
                        "The conversation remains pending."
                    ),
                ) from exc

            finally:
                await tms_client.close()

        elif updated.state == ConversationState.ACTION_PENDING:
            if updated.customer_opted_out:
                reply = _localized_message(
                    updated.language,
                    "pending_opt_out",
                )
            else:
                reply = _localized_message(
                    updated.language,
                    "pending_retry",
                )

        latest_conversation = repository.get(conversation_id)
        latest_conversation = latest_conversation.model_copy(
            update={
                "messages": [
                    *latest_conversation.messages,
                    ConversationMessage(
                        role=MessageRole.ASSISTANT,
                        text=reply,
                    ),
                ]
            }
        )
        repository.update(latest_conversation)

        return CustomerMessageResponse(
            messages=[ConversationMessageResponse(text=reply)]
        )

    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        ) from exc
