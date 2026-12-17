"""Read-only payment history."""

from datetime import datetime, timezone
from decimal import Decimal

from ninja import Schema
from pydantic import AwareDatetime, field_serializer


class MemberPaymentOut(Schema):
    payment_id: int
    contract_id: int
    amount: Decimal
    payment_date: AwareDatetime

    @field_serializer("payment_date")
    def format_date(self, value: datetime) -> str:
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

    @field_serializer("amount")
    def format_amount(self, amount: Decimal) -> str:
        return format(amount, ".2f")


class PaymentPage(Schema):
    items: list[MemberPaymentOut]
    count: int


class PaymentError(Schema):
    detail: str


class PaymentValidationError(Schema):
    detail: list[dict]
