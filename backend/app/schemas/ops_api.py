from pydantic import BaseModel, ConfigDict, Field


class OpsStartConversationRequest(BaseModel):
    """Operator request to start an NDR recovery conversation."""

    model_config = ConfigDict(extra="forbid")

    awb: str = Field(min_length=1, max_length=100)
