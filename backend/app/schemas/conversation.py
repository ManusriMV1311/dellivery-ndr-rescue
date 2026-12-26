from datetime import UTC, datetime
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from app.models.conversation import (
    ConversationState,
    CustomerLanguage,
    MessageRole,
    NDRReasonCode,
    ResolutionAction,
)


class ConversationMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: MessageRole
    text: str = Field(min_length=1, max_length=2000)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ConversationSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: str = Field(default_factory=lambda: str(uuid4()))

    awb: str = Field(min_length=1)
    reason_code: NDRReasonCode

    state: ConversationState = ConversationState.CREATED
    language: CustomerLanguage = CustomerLanguage.UNKNOWN

    action: ResolutionAction = ResolutionAction.NONE

    collected_details: dict[str, str] = Field(default_factory=dict)

    customer_confirmed: bool = False
    customer_opted_out: bool = False

    messages: list[ConversationMessage] = Field(default_factory=list)

    reminder_count: int = Field(default=0, ge=0, le=1)

    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
