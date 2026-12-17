"""Input, output and error schemas for contract cancellations (US-21 / CT-05)."""

from typing import Literal

from ninja import Schema
from pydantic import Field, field_validator

from api.models.contract_status import ContractStatus
from api.schemas.member_contracts import ContractCancellationOut


class ContractCancellationIn(Schema):
    observation: str = Field(
        ...,
        min_length=1,
        description="Mandatory reason describing why the contract is cancelled.",
    )

    @field_validator("observation")
    @classmethod
    def validate_observation(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("observation must not be blank.")
        return normalized


class ContractCancellationEventOut(ContractCancellationOut):
    """Persisted CONTRACT_STATUS_HISTORY cancellation event compatible with US-09."""

    id: int
    contract_id: int
    status: Literal[ContractStatus.CANCELLED]


class CancellationErrorOut(Schema):
    detail: str


class CancellationValidationErrorOut(Schema):
    detail: list[dict]
