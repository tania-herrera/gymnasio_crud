"""Contract status history model."""

from django.db import models

from api.models.contract_status import (
    ContractStatus,
    contract_status_constraint,
)


class ContractStatusHistory(models.Model):
    """Record a contract status transition."""

    contract = models.ForeignKey(
        "api.Contract",
        on_delete=models.PROTECT,
    )
    status = models.CharField(
        max_length=15,
        choices=ContractStatus.choices,
    )
    changed_at = models.DateTimeField()
    observation = models.TextField(
        blank=True,
        default="",
    )

    class Meta:
        db_table = "contract_status_history"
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
