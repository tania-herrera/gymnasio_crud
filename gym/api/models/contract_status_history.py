"""Contract status history model."""

from django.db import models
from django.utils.translation import gettext_lazy as _

from api.models.contract_status import (
    ContractStatus,
    contract_status_constraint,
)


class ContractStatusHistory(models.Model):
    """Record a contract status transition."""

    contract = models.ForeignKey(
        "api.Contract",
        on_delete=models.PROTECT,
        verbose_name=_("Contract"),
        help_text=_("The contract for which this status transition is recorded."),
    )
    status = models.CharField(
        max_length=15,
        choices=ContractStatus.choices,
        verbose_name=_("Status"),
        help_text=_("The status of the contract."),
    )
    changed_at = models.DateTimeField(
        verbose_name=_("Changed At"),
        help_text=_("The date and time when the status was changed."),
    )
    observation = models.TextField(
        blank=True,
        default="",
        verbose_name=_("Observation"),
        help_text=_("An observation about the status transition."),
    )

    class Meta:
        db_table = "contract_status_history"
        verbose_name = _("Contract Status History")
        verbose_name_plural = _("Contracts Status History")
        constraints = [
            contract_status_constraint(),
            models.CheckConstraint(
                condition=(
                    ~models.Q(status=ContractStatus.CANCELLED)
                    | ~models.Q(observation="")
                ),
                name="contract_cancelled_requires_observation",
            ),
        ]
