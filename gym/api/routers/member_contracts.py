"""US-09. Register on the members router once the shared models are available."""

from django.db.models import OuterRef, Subquery
from ninja import Path, Router
from ninja.errors import HttpError
from ninja.pagination import LimitOffsetPagination, paginate
from pydantic import ValidationError

from api.logs import get
from api.models.contract_status import ContractStatus
from api.schemas.member_contracts import MemberContractOut

logger = get()


class _ContractPageSource:
    """Let Ninja count and slice in SQL before mapping the requested rows."""

    def __init__(self, rows):
        self.rows = rows

    def __len__(self):
        return self.rows.count()

    def __getitem__(self, page: slice):
        return [_serialize(row) for row in self.rows[page]]


def _serialize(row) -> MemberContractOut:
    cancellation = None
    if row.cancelled_at is not None:
        cancellation = {
            "changed_at": row.cancelled_at,
            "observation": row.cancel_reason,
        }
    try:
        return MemberContractOut(
            id=row.pk,
            plan=row.instalment_plan,
            start_date=row.start_date,
            end_date=row.end_date,
            current_status=row.current_status,
            payment=getattr(row, "payment", None),
            cancellation=cancellation,
        )
    except ValidationError as exc:
        # Keep payloads, observations and validation messages out of logs.
        error = exc.errors(include_input=False, include_context=False)[0]
        logger.error(
            "Invalid contract output: pk=%s field=%s type=%s",
            row.pk,
            error["loc"],
            error["type"],
        )
        raise HttpError(500, "Internal server error") from None


def register_member_contracts(
    router: Router, member_model, contract_model, history_model, *, can_view=None
):
    @router.get(
        "/{member_id}/contracts",
        response=list[MemberContractOut],
        summary="List a member's contracts",
        description=(
            "Read-only, ordered by contract ID ascending. Default and maximum page "
            "size: 10. Larger limits are reduced to 10. Offset defaults to 0. "
            "Count is the member's total before pagination. "
            "401: Unauthorized. 403: Forbidden. 404: Member not found. "
            "422: Invalid parameters. 500: Internal server error."
        ),
    )
    @paginate(LimitOffsetPagination, max_limit=10)
    def list_member_contracts(request, member_id: int = Path(..., gt=0)):
        if can_view is not None and not can_view(request.auth, member_id):
            logger.warning(
                "list_member_contracts: access denied member_id=%s (user=%s)",
                member_id,
                request.auth,
            )
            raise HttpError(403, "Forbidden")
        if not member_model.objects.filter(pk=member_id).exists():
            logger.debug(
                "list_member_contracts: member_id=%s not found (user=%s)",
                member_id,
                request.auth,
            )
            raise HttpError(404, "Member not found")

        events = history_model.objects.filter(contract_id=OuterRef("pk")).order_by(
            "-changed_at", "-pk"
        )
        cancellations = events.filter(status=ContractStatus.CANCELLED)
        rows = (
            contract_model.objects.filter(member_id=member_id)
            .select_related("instalment_plan", "payment")
            .annotate(
                current_status=Subquery(events.values("status")[:1]),
                cancelled_at=Subquery(cancellations.values("changed_at")[:1]),
                cancel_reason=Subquery(cancellations.values("observation")[:1]),
            )
            .order_by("pk")
        )
        logger.debug(
            "list_member_contracts: member_id=%s count=%s (user=%s)",
            member_id,
            rows.count(),
            request.auth,
        )
        return _ContractPageSource(rows)
