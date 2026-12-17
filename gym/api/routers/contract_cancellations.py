"""US-21. Register on the JWT-protected contracts router once US-07 models exist."""

from collections.abc import Callable
from datetime import datetime
from typing import Any

from django.utils import timezone
from ninja import Path, Router, Status
from ninja.errors import HttpError
from pydantic import ValidationError

from api.logs import get
from api.repositories.contract_cancellation_repository import (
    DjangoContractCancellationStore,
)
from api.schemas.contract_cancellations import (
    CancellationErrorOut,
    CancellationValidationErrorOut,
    ContractCancellationEventOut,
    ContractCancellationIn,
)
from api.services.contract_cancellation_service import (
    CancellationConflictError,
    CancellationNotAllowedError,
    ContractCancellationStore,
    ContractNotFoundError,
    ContractStateInconsistencyError,
    InvalidCancellationDataError,
    cancel_contract,
)

logger = get()

_RESPONSES = {
    200: ContractCancellationEventOut,
    201: ContractCancellationEventOut,
    401: CancellationErrorOut,
    403: CancellationErrorOut,
    404: CancellationErrorOut,
    409: CancellationErrorOut,
    422: CancellationValidationErrorOut,
    500: CancellationErrorOut,
}


def is_admin_operator(user: Any) -> bool:
    """Default administrator policy based on Django's active staff/superuser flags."""
    return bool(
        user is not None
        and getattr(user, "is_active", False)
        and (getattr(user, "is_staff", False) or getattr(user, "is_superuser", False))
    )


def register_contract_cancellations(
    router: Router,
    contract_model,
    history_model,
    *,
    can_cancel: Callable[[Any], bool] = is_admin_operator,
    store_factory: Callable[[], ContractCancellationStore] | None = None,
    now_provider: Callable[[], datetime] = timezone.now,
):
    """Register POST /{contract_id}/cancellations on a contracts router."""
    build_store = store_factory or (
        lambda: DjangoContractCancellationStore(contract_model, history_model)
    )

    @router.post(
        "/{contract_id}/cancellations",
        response=_RESPONSES,
        summary="Cancel a formalized contract",
        description=(
            "Appends a terminal `cancelled` event with a mandatory observation to "
            "`CONTRACT_STATUS_HISTORY` for contracts in `pending_start` or `active` "
            "state before `end_date`. Preserves the contract, its dates, payments "
            "and prior history. Returns 201 on first cancellation and 200 on an "
            "idempotent equivalent retry; returns 409 on incompatible state or "
            "conflicting observation."
        ),
    )
    def create_contract_cancellation(
        request,
        payload: ContractCancellationIn,
        contract_id: int = Path(..., gt=0),
    ):
        if request.auth is None:
            raise HttpError(401, "Unauthorized")
        if not can_cancel(request.auth):
            raise HttpError(403, "Forbidden")

        try:
            outcome = cancel_contract(
                contract_id=contract_id,
                observation=payload.observation,
                cancellation_store=build_store(),
                now=now_provider(),
            )
        except ContractNotFoundError:
            logger.debug(
                "cancel_contract: id=%s not found (user=%s)", contract_id, request.auth
            )
            raise HttpError(404, "Contract not found") from None
        except (CancellationNotAllowedError, CancellationConflictError) as exc:
            logger.warning(
                "cancel_contract: id=%s conflict (user=%s): %s",
                contract_id,
                request.auth,
                exc,
            )
            raise HttpError(409, str(exc)) from None
        except InvalidCancellationDataError as exc:
            logger.warning(
                "cancel_contract: id=%s invalid data (user=%s): %s",
                contract_id,
                request.auth,
                exc,
            )
            raise HttpError(422, str(exc)) from None
        except ContractStateInconsistencyError as exc:
            logger.error(
                "Contract cancellation inconsistency: contract_id=%s code=%s (user=%s)",
                contract_id,
                exc.reason_code,
                request.auth,
            )
            raise HttpError(500, "Internal server error") from None

        try:
            body = ContractCancellationEventOut(
                id=outcome.event.pk,
                contract_id=outcome.event.contract_id,
                status=outcome.event.status,
                changed_at=outcome.event.changed_at,
                observation=outcome.event.observation,
            )
        except ValidationError as exc:
            error = exc.errors(include_input=False, include_context=False)[0]
            logger.error(
                "cancel_contract: output error contract_id=%s field=%s type=%s (user=%s)",
                contract_id,
                error["loc"],
                error["type"],
                request.auth,
            )
            raise HttpError(500, "Internal server error") from None

        if outcome.created:
            logger.info(
                "cancel_contract: id=%s cancelled event_id=%s (user=%s)",
                contract_id,
                outcome.event.pk,
                request.auth,
            )
        else:
            logger.info(
                "cancel_contract: id=%s idempotent retry event_id=%s (user=%s)",
                contract_id,
                outcome.event.pk,
                request.auth,
            )
        return Status(201 if outcome.created else 200, body)
