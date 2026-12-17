"""US-10. Mount on the JWT-protected members router after integration."""

import csv

from django.http import HttpResponse
from ninja import Path, Query, Router
from ninja.errors import HttpError
from pydantic import ValidationError

from api.logs import get
from api.schemas.member_payments import (
    MemberPaymentOut,
    PaymentError,
    PaymentPage,
    PaymentValidationError,
)

logger = get()

_ERRORS = {
    401: PaymentError,
    403: PaymentError,
    404: PaymentError,
    422: PaymentValidationError,
    500: PaymentError,
}


def _payment(row) -> MemberPaymentOut:
    try:
        return MemberPaymentOut(
            payment_id=row.pk,
            contract_id=row.contract_id,
            amount=row.amount,
            payment_date=row.payment_date,
        )
    except ValidationError as exc:
        # Keep payment data and validation inputs out of the error response and logs.
        error = exc.errors(include_input=False, include_context=False)[0]
        logger.error(
            "Invalid payment output: pk=%s field=%s type=%s",
            row.pk,
            error["loc"],
            error["type"],
        )
        raise HttpError(500, "Internal server error") from None


def register_member_payments(
    router: Router, member_model, payment_model, can_view, *, can_export=None
):
    """Require the shared authorization policy before exposing either route."""
    export_policy = can_export if can_export is not None else can_view

    def history(request, member_id, policy):
        if not policy(request.auth, member_id):
            logger.warning(
                "member_payments: access denied member_id=%s (user=%s)",
                member_id,
                request.auth,
            )
            raise HttpError(403, "Forbidden")
        if not member_model.objects.filter(pk=member_id).exists():
            logger.debug(
                "member_payments: member_id=%s not found (user=%s)",
                member_id,
                request.auth,
            )
            raise HttpError(404, "Member not found")
        return payment_model.objects.filter(contract__member_id=member_id).order_by(
            "-payment_date", "-pk"
        )

    @router.get(
        "/{member_id}/payments",
        response={200: PaymentPage, **_ERRORS},
        summary="List member payments, newest first",
        description="Includes cancelled contracts. Limits above 10 are reduced to 10.",
    )
    def list_payments(
        request,
        member_id: int = Path(..., gt=0),
        limit: int = Query(10, ge=1),
        offset: int = Query(0, ge=0),
    ):
        rows = history(request, member_id, can_view)
        total = rows.count()
        page = rows[offset : offset + min(limit, 10)]
        logger.debug(
            "list_payments: member_id=%s total=%s offset=%s limit=%s (user=%s)",
            member_id,
            total,
            offset,
            limit,
            request.auth,
        )
        return {"count": total, "items": [_payment(row) for row in page]}

    @router.get(
        "/{member_id}/payments.csv",
        response={200: None, **_ERRORS},
        summary="Download all member payments, including cancelled contracts",
        openapi_extra={
            "responses": {
                200: {"content": {"text/csv": {"schema": {"type": "string"}}}}
            }
        },
    )
    def export_payments(request, member_id: int = Path(..., gt=0)):
        rows = history(request, member_id, export_policy)
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (
            f'attachment; filename="payments-{member_id}.csv"'
        )
        writer = csv.DictWriter(
            response, fieldnames=list(MemberPaymentOut.model_fields)
        )
        writer.writeheader()
        count = 0
        for row in rows.iterator():
            writer.writerow(_payment(row).model_dump(mode="json"))
            count += 1
        logger.info(
            "export_payments: member_id=%s rows=%s (user=%s)",
            member_id,
            count,
            request.auth,
        )
        return response
