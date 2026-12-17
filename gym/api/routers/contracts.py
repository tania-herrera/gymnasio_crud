"""Contract API endpoints for US-07."""

from typing import Annotated

from ninja import Header, Router, Schema, Status
from ninja import Path as PathParam
from ninja.errors import HttpError

from api.exceptions import PaymentRegistrationError
from api.logs import get
from api.models import Contract, ContractStatusHistory
from api.permissions import has_operator_perm, is_active_user
from api.routers.contract_cancellations import register_contract_cancellations
from api.schemas.contracts import (
    ContractIn,
    ContractOut,
    serialize_contract,
)
from api.services.contract_service import (
    ContractOverlapError,
    ContractReferenceError,
    IdempotencyConflictError,
    InvalidIdempotencyKeyError,
    PlanUnavailableError,
    formalize_contract,
    formalize_contract_idempotent,
)

logger = get()

router = Router(tags=["Contracts"])


class ContractError(Schema):
    """Standard contract error response."""

    detail: str


class ContractValidationError(Schema):
    """Request validation error response."""

    detail: str | list[dict]


def _serialize_contract_payload(contract: Contract) -> dict:
    """Serialize a formalized contract to JSON-compatible output."""
    try:
        return serialize_contract(contract).model_dump(mode="json")
    except Exception:
        logger.error("Contract serialization failed.")
        raise HttpError(500, "Internal server error") from None


@router.post(
    "",
    response={
        201: ContractOut,
        401: ContractError,
        404: ContractError,
        409: ContractError,
        422: ContractValidationError,
        500: ContractError,
    },
    summary="Formalize a contract",
    description=(
        "Creates a contract, registers its full payment "
        "and records its initial status history atomically. "
        "Supports optional Idempotency-Key header."
    ),
)
def create_contract(
    request,
    payload: ContractIn,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
):
    """Formalize a contract using the shared business service."""

    try:
        result = formalize_contract_idempotent(
            registered_by=request.auth,
            member_id=payload.member_id,
            instalment_plan_id=payload.instalment_plan_id,
            venue_id=payload.venue_id,
            start_date=payload.start_date,
            amount=payload.payment.amount,
            serializer=_serialize_contract_payload,
            idempotency_key=idempotency_key,
            formalizer=formalize_contract,
        )

    except HttpError:
        raise

    except ContractReferenceError as exc:
        logger.warning(
            "create_contract: reference error member_id=%s plan_id=%s venue_id=%s (user=%s): %s",
            payload.member_id,
            payload.instalment_plan_id,
            payload.venue_id,
            request.auth,
            exc,
        )
        raise HttpError(404, str(exc)) from exc

    except (
        IdempotencyConflictError,
        PlanUnavailableError,
        ContractOverlapError,
    ) as exc:
        logger.warning(
            "create_contract: conflict member_id=%s (user=%s): %s",
            payload.member_id,
            request.auth,
            exc,
        )
        raise HttpError(409, str(exc)) from exc

    except InvalidIdempotencyKeyError as exc:
        logger.warning(
            "create_contract: invalid idempotency key (user=%s): %s", request.auth, exc
        )
        raise HttpError(422, str(exc)) from exc

    except PaymentRegistrationError:
        logger.warning(
            "create_contract: invalid payment member_id=%s (user=%s)",
            payload.member_id,
            request.auth,
        )
        raise HttpError(422, "Invalid contract payment.") from None

    except ValueError:
        logger.warning(
            "create_contract: invalid data member_id=%s (user=%s)",
            payload.member_id,
            request.auth,
        )
        raise HttpError(422, "Invalid contract data.") from None

    except Exception:
        logger.error(
            "create_contract: unexpected error member_id=%s (user=%s)",
            payload.member_id,
            request.auth,
        )
        raise HttpError(500, "Internal server error") from None

    logger.info(
        "create_contract: id=%s member_id=%s plan_id=%s venue_id=%s (user=%s)",
        result.get("id") if isinstance(result, dict) else getattr(result, "id", "?"),
        payload.member_id,
        payload.instalment_plan_id,
        payload.venue_id,
        request.auth,
    )
    return Status(201, result)


@router.get(
    "/{contract_id}",
    response={
        200: ContractOut,
        401: ContractError,
        403: ContractError,
        404: ContractError,
        422: ContractValidationError,
        500: ContractError,
    },
    summary="Retrieve a contract",
    description=(
        "Returns a contract, its payment and its current "
        "status derived from the status history."
    ),
)
def get_contract(
    request,
    contract_id: Annotated[int, PathParam(gt=0)],
):
    """Retrieve a formalized contract without modifying records."""

    try:
        qs = Contract.objects.select_related("instalment_plan", "payment")
        if has_operator_perm(request.auth, "api.view_contract"):
            contract = qs.get(pk=contract_id)
        elif is_active_user(request.auth) and request.auth.has_perm(
            "api.view_contract"
        ):
            contract = qs.filter(
                pk=contract_id, member__person__user_id=request.auth.pk
            ).first()
            if contract is None:
                logger.warning(
                    "get_contract: access denied id=%s (user=%s)",
                    contract_id,
                    request.auth,
                )
                raise HttpError(403, "Forbidden")
        else:
            logger.warning(
                "get_contract: access denied id=%s (user=%s)",
                contract_id,
                request.auth,
            )
            raise HttpError(403, "Forbidden")
        logger.debug("get_contract: id=%s (user=%s)", contract_id, request.auth)
        return serialize_contract(contract)

    except HttpError:
        raise

    except Contract.DoesNotExist:
        logger.debug(
            "get_contract: id=%s not found (user=%s)", contract_id, request.auth
        )
        raise HttpError(404, "Contract not found.") from None

    except Exception:
        logger.error(
            "get_contract: unexpected error id=%s (user=%s)", contract_id, request.auth
        )
        raise HttpError(500, "Internal server error") from None


register_contract_cancellations(router, Contract, ContractStatusHistory)
