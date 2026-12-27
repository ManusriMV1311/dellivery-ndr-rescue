import logging

import httpx
from fastapi import APIRouter, HTTPException, Query, Request, status

from app.agents.conversation_orchestrator import (
    ConversationOrchestrator,
    UnsupportedNDRReasonError,
)
from app.api.eval import _localized_message
from app.core.config import settings
from app.integrations.tms_client import TMSClient
from app.models.conversation import MessageRole
from app.schemas.conversation import ConversationMessage
from app.schemas.eval_api import (
    ConversationMessageResponse,
    StartConversationResponse,
)
from app.schemas.ops_api import OpsStartConversationRequest
from app.services.conversation_repository import (
    ConversationNotFoundError,
    InMemoryConversationRepository,
)
from app.services.ndr_service import NDRService
from app.services.shipment_service import ShipmentService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/ops", tags=["Operations"])


@router.get("/ndr")
async def get_ndr_events(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=100),
) -> dict:
    """Return a safe, paginated view of NDR events for the operations console."""

    if not settings.TMS_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TMS credentials are not configured",
        )

    client = TMSClient(api_key=settings.TMS_API_KEY)

    try:
        service = NDRService(client, per_page=per_page)
        result = await service.fetch_page(page)

        records = [
            {
                "ndr_id": record.ndr_id,
                "awb": record.awb,
                "brand": record.brand,
                "reason_code": record.reason_code,
                "attempt_no": record.attempt_no,
                "attempted_at": record.attempted_at.isoformat(),
                "payment_mode": record.payment_mode,
                "preferred_language": record.customer.preferred_language,
            }
            for record in result.data
        ]

        return {
            "data": records,
            "page": result.page,
            "per_page": result.per_page,
            "total": result.total,
            "next_page": result.next_page,
        }

    except httpx.HTTPError as exc:
        logger.exception("TMS NDR read failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve NDR events from the TMS",
        ) from exc

    except ValueError as exc:
        logger.exception("TMS NDR response validation failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="TMS returned an invalid NDR response",
        ) from exc

    finally:
        await client.close()


@router.get("/shipments/{awb}")
async def get_shipment_details(awb: str) -> dict:
    """Return a privacy-safe shipment view for the operations console."""

    if not settings.TMS_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TMS credentials are not configured",
        )

    client = TMSClient(api_key=settings.TMS_API_KEY)

    try:
        service = ShipmentService(client)
        shipment = await service.get_shipment(awb)

        next_attempt = shipment.next_attempt

        if isinstance(next_attempt, dict):
            next_attempt = {
                key: next_attempt[key]
                for key in ("date", "slot")
                if key in next_attempt
            }

        timeline = [
            {
                "at": event.at.isoformat(),
                "event": event.event,
            }
            for event in shipment.timeline
        ]

        return {
            "awb": shipment.awb,
            "brand": shipment.brand,
            "status": shipment.status,
            "payment_mode": shipment.payment_mode,
            "cod_amount": shipment.cod_amount,
            "next_attempt": next_attempt,
            "opted_out": shipment.opted_out,
            "timeline": timeline,
        }

    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Shipment not found",
            ) from exc

        logger.exception("TMS shipment read failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve shipment details from the TMS",
        ) from exc

    except httpx.HTTPError as exc:
        logger.exception("TMS shipment read failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve shipment details from the TMS",
        ) from exc

    except ValueError as exc:
        logger.exception("TMS shipment response validation failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="TMS returned an invalid shipment response",
        ) from exc

    finally:
        await client.close()


@router.get("/conversations")
async def get_conversations(request: Request) -> dict:
    """Return privacy-safe conversation metadata for the operations console."""

    repository: InMemoryConversationRepository = (
        request.app.state.conversation_repository
    )

    conversations = repository.list_all()

    records = [
        {
            "conversation_id": conversation.conversation_id,
            "awb": conversation.awb,
            "reason_code": conversation.reason_code.value,
            "language": conversation.language.value,
            "state": conversation.state.value,
            "action": conversation.action.value,
            "customer_confirmed": conversation.customer_confirmed,
            "customer_opted_out": conversation.customer_opted_out,
            "reminder_count": conversation.reminder_count,
            "created_at": conversation.created_at.isoformat(),
            "updated_at": conversation.updated_at.isoformat(),
        }
        for conversation in conversations
    ]

    return {
        "data": records,
        "total": len(records),
    }


@router.get("/conversations/{conversation_id}")
async def get_conversation_detail(
    conversation_id: str,
    request: Request,
) -> dict:
    """Return a conversation and its stored transcript."""

    repository: InMemoryConversationRepository = (
        request.app.state.conversation_repository
    )

    try:
        conversation = repository.get(conversation_id)
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        ) from exc

    return {
        "conversation_id": conversation.conversation_id,
        "awb": conversation.awb,
        "messages": [
            {
                "role": message.role.value,
                "text": message.text,
                "timestamp": message.timestamp.isoformat(),
            }
            for message in conversation.messages
        ],
    }


@router.post(
    "/conversations",
    response_model=StartConversationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def ops_start_conversation(
    payload: OpsStartConversationRequest,
    request: Request,
) -> StartConversationResponse:
    """Start an NDR recovery conversation using server-side TMS credentials."""

    if not settings.TMS_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="TMS credentials are not configured",
        )

    client = TMSClient(api_key=settings.TMS_API_KEY)

    try:
        ndr_service = NDRService(client)
        record = await ndr_service.find_by_awb(payload.awb)

        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No NDR record found for the supplied AWB",
            )

        repository: InMemoryConversationRepository = (
            request.app.state.conversation_repository
        )

        orchestrator = ConversationOrchestrator(repository)

        try:
            conversation = orchestrator.create_from_ndr(record)
        except UnsupportedNDRReasonError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=str(exc),
            ) from exc

        request.app.state.conversation_api_keys[conversation.conversation_id] = (
            settings.TMS_API_KEY
        )

        initial_message = _localized_message(
            conversation.language,
            "initial",
            conversation.reason_code,
        )

        conversation.messages.append(
            ConversationMessage(
                role=MessageRole.ASSISTANT,
                text=initial_message,
            )
        )
        repository.update(conversation)

        return StartConversationResponse(
            conversation_id=conversation.conversation_id,
            messages=[ConversationMessageResponse(text=initial_message)],
        )

    except httpx.HTTPError as exc:
        logger.exception("TMS NDR lookup failed while starting recovery")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve the NDR record from the TMS",
        ) from exc

    except ValueError as exc:
        logger.exception("Invalid TMS NDR data while starting recovery")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="TMS returned invalid NDR data",
        ) from exc

    finally:
        await client.close()
