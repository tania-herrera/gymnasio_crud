"""InstalmentPlan model for the gym API (US-02 / CT-02)."""

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class InstalmentPlan(models.Model):
    """Subscription pricing plan offered by the gym."""

    class PaymentFrequency(models.TextChoices):
        MONTHLY = "monthly", "Monthly payment"
        ONE_TIME = "one_time", "One-time payment"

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
        help_text="Plan price in currency units (must be greater than 0).",
    )
    payment_frequency = models.CharField(
        max_length=20,
        choices=PaymentFrequency.choices,
        default=PaymentFrequency.MONTHLY,
        help_text="Payment frequency: monthly or one_time.",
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
        """Return True if this plan is referenced by any existing contract."""
        for relation in self._meta.related_objects:
            accessor = relation.get_accessor_name()
            related_manager = getattr(self, accessor, None)
            if related_manager is not None and related_manager.exists():
                return True
        return False
