"""Idempotency persistence model for contract formalization (US-07)."""

from django.conf import settings
from django.db import models


class ContractIdempotency(models.Model):
    """Technical record for contract creation retries.

    Stores two independent SHA-256 hex digests (64 lowercase chars):
    - ``idempotency_key_hash``: digest of the validated ``Idempotency-Key`` header.
    - ``request_fingerprint``: digest of the canonical functional request payload.
    """

    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
    )

    idempotency_key_hash = models.CharField(max_length=64)

    request_fingerprint = models.CharField(max_length=64)

    contract = models.OneToOneField(
        "api.Contract",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
    )

    response = models.JSONField(
        null=True,
        blank=True,
    )

    class Meta:
        db_table = "contract_idempotency"

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "registered_by",
                    "idempotency_key_hash",
                ],
                name="unique_contract_idempotency_key",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        contract__isnull=True,
                        response__isnull=True,
                    )
                    | models.Q(
                        contract__isnull=False,
                        response__isnull=False,
                    )
                ),
                name="contract_idempotency_result_pair",
            ),
        ]
