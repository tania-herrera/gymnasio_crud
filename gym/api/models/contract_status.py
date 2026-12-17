"""Canonical contract history codes shared by the contracting workflows."""

from django.db import models
from django.db.models.lookups import In
from django.utils.translation import gettext_lazy as _


class ContractStatus(models.TextChoices):
    """Canonical contract status codes shared by the contracting workflows."""

    PENDING_PAYMENT = "pending_payment", _("Pending payment")
    PENDING_START = "pending_start", _("Pending start")
    ACTIVE = "active", _("Active")
    EXPIRED = "expired", _("Expired")
    CANCELLED = "cancelled", _("Cancelled")


def contract_status_constraint() -> models.CheckConstraint:
    """Require exact ASCII codes on the non-null history field named status."""
    # MySQL's default collation equates case and accent variants. Compare the
    # bytes as hex on both MySQL and UTF-8 SQLite, leaving the field unchanged.
    encoded = models.Func("status", function="HEX", output_field=models.CharField())
    codes = [value.encode("ascii").hex().upper() for value in ContractStatus.values]
    return models.CheckConstraint(
        name="contract_history_status_exact",
        condition=In(encoded, codes),
    )
