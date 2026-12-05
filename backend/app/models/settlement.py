from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictStr


class ApproveRequest(BaseModel):
    """Body of POST /plans/{id}/approve.

    Demo-only explicit consent with controlled local wallets; not production
    identity verification. plan_hash is optional: when sent it must equal the
    plan's content_hash, proving the user reviewed exactly this plan.
    """

    model_config = ConfigDict(extra="forbid")

    consenting_participant_ids: list[StrictStr] = Field(min_length=1)
    confirm: StrictBool
    plan_hash: StrictStr | None = None
