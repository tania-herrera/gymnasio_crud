"""One confirmed payment per contract (CT-04)."""

from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Payment(models.Model):
    contract = models.OneToOneField(
        "api.Contract",
        on_delete=models.PROTECT,
        related_name="payment",
        verbose_name=_("Contract"),
        help_text=_("The contract for which this payment is made."),
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        verbose_name=_("Amount"),
        help_text=_("The amount of the payment."),
    )
    payment_date = models.DateTimeField(
        editable=False,
        validators=[MaxValueValidator(timezone.now)],
        verbose_name=_("Payment Date"),
        help_text=_("The date when the payment was made."),
    )

    class Meta:
        db_table = "payment"
        verbose_name = _("Payment")
        verbose_name_plural = _("Payments")
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0), name="payment_amount_positive"
            )
        ]
