"""Read-only output schemas for a member's contracts (US-09)."""

from datetime import datetime
from decimal import Decimal
from typing import Literal, Self

from ninja import Schema
from pydantic import AwareDatetime, Field, computed_field, model_validator

from api.models.contract_status import ContractStatus


class ContractPlanOut(Schema):
    id: int
    name: str = Field(pattern=r"\S")
    duration: int
    price: Decimal


class ContractPaymentOut(Schema):
    id: int
    amount: Decimal
    payment_date: AwareDatetime


class ContractCancellationOut(Schema):
    changed_at: AwareDatetime
    observation: str = Field(pattern=r"\S")


class MemberContractOut(Schema):
    id: int
    plan: ContractPlanOut
    start_date: AwareDatetime
    end_date: AwareDatetime
    current_status: Literal[
        ContractStatus.PENDING_START,
        ContractStatus.ACTIVE,
        ContractStatus.EXPIRED,
        ContractStatus.CANCELLED,
    ]
    payment: ContractPaymentOut | None
    cancellation: ContractCancellationOut | None

    @computed_field
    @property
    def formalization_date(self) -> datetime | None:
        return self.payment.payment_date if self.payment is not None else None

    @model_validator(mode="after")
    def require_cancellation_details(self) -> Self:
        if (
            self.current_status == ContractStatus.CANCELLED
            and self.cancellation is None
        ):
            raise ValueError("A cancelled contract requires cancellation details")
        if (
            self.current_status != ContractStatus.CANCELLED
            and self.cancellation is not None
        ):
            raise ValueError(
                "Only a cancelled contract can include cancellation details"
            )
        return self
