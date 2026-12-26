from pydantic import BaseModel, ConfigDict, Field


class StartConversationRequest(BaseModel):
    """Request to start an NDR resolution conversation."""

    model_config = ConfigDict(extra="forbid")

    awb: str = Field(min_length=1, max_length=100)
    tms_api_key: str = Field(min_length=1)


class CustomerMessageRequest(BaseModel):
    """Customer message submitted to an active conversation."""

    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=2000)


class ConversationMessageResponse(BaseModel):
    """A message returned by the conversation API."""

    model_config = ConfigDict(extra="forbid")

    text: str


class StartConversationResponse(BaseModel):
    """Response returned when a conversation is created."""

    model_config = ConfigDict(extra="forbid")

    conversation_id: str
    messages: list[ConversationMessageResponse]


class CustomerMessageResponse(BaseModel):
    """Response returned after processing a customer message."""

    model_config = ConfigDict(extra="forbid")

    messages: list[ConversationMessageResponse]
