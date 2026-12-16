"""InstalmentPlan model for the gym API (US-02 / CT-02)."""

from decimal import Decimal

from django.apps import apps
from django.core.validators import MinValueValidator
from django.db import models


class ContractCheckUnavailableError(RuntimeError):
    """Raised when contract relationship cannot be verified yet."""


class InstalmentPlan(models.Model):
    """Subscription pricing plan offered by the gym."""

    name = models.CharField(
        max_length=100,
        unique=True,
        help_text="Unique commercial name of the instalment plan.",
    )
    duration = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="Plan duration in months (must be greater than 0).",
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="Total plan price in currency units (must be greater than 0).",
    )
    status = models.BooleanField(
        default=True,
        help_text="Indicates whether the plan is active and available for new contracts.",
    )

    class Meta:
        db_table = "instalment_plan"
        ordering = ["id"]
        verbose_name = "Instalment Plan"
        verbose_name_plural = "Instalment Plans"

    def __str__(self) -> str:
        return f"{self.name} ({self.duration}m - {self.price})"

    def has_contracts(self) -> bool:
        """Return True if this plan is referenced by any existing contract.

        Raises ContractCheckUnavailableError if the Contract model is not yet
        integrated in the application registry instead of assuming False.
        """
        try:
            contract_model = apps.get_model("api", "Contract")
        except LookupError as exc:
            raise ContractCheckUnavailableError(
                "Contract verification is unavailable until the Contract model is integrated."
            ) from exc

        return contract_model.objects.filter(instalment_plan_id=self.id).exists()
