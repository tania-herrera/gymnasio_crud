"""Contract schemas for US-07."""

from datetime import timezone
from decimal import Decimal

from ninja import Schema
from pydantic import AwareDatetime, Field

from api.models.contract_status import ContractStatus
from api.models import Contract, ContractStatusHistory
from api.schemas.member_contracts import (
    ContractPaymentOut,
    MemberContractOut,
)


class ContractPaymentIn(Schema):
    """Payment data required to formalize a contract."""

    amount: Decimal = Field(
        ...,
        gt=Decimal("0.00"),
        max_digits=10,
        decimal_places=2,
    )


class ContractIn(Schema):
    """Input data for contract formalization."""

    member_id: int = Field(..., gt=0)
    instalment_plan_id: int = Field(..., gt=0)
    venue_id: int = Field(..., gt=0)
    start_date: AwareDatetime
    payment: ContractPaymentIn


class ContractOut(MemberContractOut):
    """Output data for a formalized contract."""

    member_id: int = Field(..., gt=0)
    venue_id: int = Field(..., gt=0)
    payment: ContractPaymentOut


def serialize_contract(contract: Contract) -> ContractOut:
    """Build a read-only representation of a formalized contract."""

    latest_event = (
        ContractStatusHistory.objects.filter(contract_id=contract.pk)
        .order_by("-changed_at", "-pk")
        .first()
    )

    current_status = latest_event.status if latest_event is not None else None

    cancellation = None

    if current_status == ContractStatus.CANCELLED:
        cancellation = {
            "changed_at": latest_event.changed_at,
            "observation": latest_event.observation,
        }

    return ContractOut(
        id=contract.pk,
        member_id=contract.member_id,
        venue_id=contract.venue_id,
        plan=contract.instalment_plan,
        start_date=contract.start_date.astimezone(timezone.utc),
        end_date=contract.end_date.astimezone(timezone.utc),
        current_status=current_status,
        payment=getattr(contract, "payment", None),
        cancellation=cancellation,
    )
