from pydantic import BaseModel, ConfigDict, Field, StrictBool


class PincodeSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pincode: str = Field(pattern=r"^\d{6}$")
    valid: StrictBool
    serviceable: StrictBool
