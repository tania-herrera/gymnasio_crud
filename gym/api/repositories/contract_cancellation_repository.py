"""Django ORM adapter for the US-21 contract cancellation store contract.

The Contract and ContractStatusHistory models are injected so this adapter can
be developed and validated before US-07 models are integrated into develop.
"""

from django.db import IntegrityError, transaction

from api.models.contract_status import ContractStatus
from api.services.contract_cancellation_service import DuplicateCancellationError


class DjangoContractCancellationStore:
    """Persist contract cancellations through injected Django ORM models."""

    def __init__(self, contract_model, history_model):
        self.contract_model = contract_model
        self.history_model = history_model

    def transaction(self):
        return transaction.atomic()

    def get_contract_for_update(self, contract_id: int):
        return (
            self.contract_model.objects.select_for_update()
            .filter(pk=contract_id)
            .first()
        )

    def get_latest_status_event(self, contract_id: int):
        return (
            self.history_model.objects.filter(contract_id=contract_id)
            .order_by("-changed_at", "-pk")
            .first()
        )

    def create_cancellation_event(self, *, contract, changed_at, observation):
        try:
            with transaction.atomic():
                return self.history_model.objects.create(
                    contract=contract,
                    status=ContractStatus.CANCELLED,
                    changed_at=changed_at,
                    observation=observation,
                )
        except IntegrityError as exc:
            latest = self.get_latest_status_event(contract.pk)
            if (
                latest is not None
                and getattr(latest, "status", None) == ContractStatus.CANCELLED
            ):
                raise DuplicateCancellationError(
                    "Contract has already been cancelled."
                ) from exc
            raise
