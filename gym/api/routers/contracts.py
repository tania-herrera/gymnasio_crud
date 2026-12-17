"""Contract API endpoints for US-07."""

import logging
from typing import Annotated

from ninja import Header, Router, Schema, Status
from ninja import Path as PathParam
from ninja.errors import HttpError

from api.models import Contract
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
from api.services.payment_service import PaymentRegistrationError


logger = logging.getLogger(__name__)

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
        raise HttpError(404, str(exc)) from exc

    except (
        IdempotencyConflictError,
        PlanUnavailableError,
        ContractOverlapError,
    ) as exc:
        raise HttpError(409, str(exc)) from exc

    except InvalidIdempotencyKeyError as exc:
        raise HttpError(422, str(exc)) from exc

    except PaymentRegistrationError:
        raise HttpError(422, "Invalid contract payment.") from None

    except ValueError:
        raise HttpError(422, "Invalid contract data.") from None

    except Exception:
        logger.error("Contract formalization failed.")
        raise HttpError(500, "Internal server error") from None

    return Status(201, result)


@router.get(
    "/{contract_id}",
    response={
        200: ContractOut,
        401: ContractError,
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
        contract = Contract.objects.select_related("instalment_plan", "payment").get(
            pk=contract_id
        )

        return serialize_contract(contract)

    except Contract.DoesNotExist:
        raise HttpError(404, "Contract not found.") from None

    except Exception:
        logger.error("Contract retrieval failed.")
        raise HttpError(500, "Internal server error") from None
