"""One confirmed payment per contract (CT-04)."""

from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Payment(models.Model):
    contract = models.OneToOneField(
        "api.Contract", on_delete=models.PROTECT, related_name="payment"
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    payment_date = models.DateTimeField(
        editable=False, validators=[MaxValueValidator(timezone.now)]
    )

    class Meta:
        db_table = "payment"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0), name="payment_amount_positive"
            )
        ]
