"""Idempotency persistence model for contract formalization (US-07)."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class ContractIdempotency(models.Model):
    """Technical record for contract creation retries.

    Stores two independent SHA-256 hex digests (64 lowercase chars):
    - ``idempotency_key_hash``: digest of the validated ``Idempotency-Key`` header.
    - ``request_fingerprint``: digest of the canonical functional request payload.
    """

    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        verbose_name=_("Registered By"),
        help_text=_("The user who registered this idempotency record."),
    )

    idempotency_key_hash = models.CharField(
        max_length=64,
        verbose_name=_("Idempotency Key Hash"),
        help_text=_("The SHA-256 hash of the validated Idempotency-Key header."),
    )

    request_fingerprint = models.CharField(
        max_length=64,
        verbose_name=_("Request Fingerprint"),
        help_text=_("The SHA-256 hash of the canonical functional request payload."),
    )

    contract = models.OneToOneField(
        "api.Contract",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        verbose_name=_("Contract"),
        help_text=_("The contract associated with this idempotency record."),
    )

    response = models.JSONField(
        null=True,
        blank=True,
        verbose_name=_("Response"),
        help_text=_("The response for this idempotency record."),
    )

    class Meta:
        db_table = "contract_idempotency"
        verbose_name = _("Contract Idempotency")
        verbose_name_plural = _("Contracts Idempotency")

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
