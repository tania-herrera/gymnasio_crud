"""AccessControl model for manual member entry logging (US-14 / CT-06)."""

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class AccessControl(models.Model):
    """Audit log recording each manual access attempt of an identified member."""

    class AccessMethod(models.TextChoices):
        MANUAL = "manual", _("Manual")

    class AccessResult(models.TextChoices):
        ALLOWED = "allowed", _("Allowed")
        DENIED = "denied", _("Denied")

    member = models.ForeignKey(
        "api.Member",
        on_delete=models.PROTECT,
        related_name="access_controls",
        verbose_name=_("Member"),
        help_text=_("Member associated with this access control entry."),
    )
    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="registered_access_controls",
        verbose_name=_("Registered By"),
        help_text=_("User who registered this access control entry."),
    )
    venue = models.ForeignKey(
        "api.Venue",
        on_delete=models.PROTECT,
        related_name="access_controls",
        verbose_name=_("Venue"),
        help_text=_("Venue associated with this access control entry."),
    )
    access_method = models.CharField(
        max_length=20,
        choices=AccessMethod.choices,
        default=AccessMethod.MANUAL,
        verbose_name=_("Access Method"),
        help_text=_("Method used to grant or deny access."),
    )
    access_date = models.DateTimeField(default=timezone.now)
    result = models.CharField(
        max_length=20,
        choices=AccessResult.choices,
        verbose_name=_("Result"),
        help_text=_("Outcome of the access control attempt."),
    )
    idempotency_key = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        verbose_name=_("Idempotency Key"),
        help_text=_("Key to ensure idempotent access control entries."),
    )
    request_fingerprint = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        verbose_name=_("Request Fingerprint"),
        help_text=_("Fingerprint of the access request."),
    )
    denial_detail = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("Denial Detail"),
        help_text=_("Additional details about the denial."),
    )

    class Meta:
        db_table = "access_control"
        ordering = ["-access_date", "-id"]
        verbose_name = _("Access Control")
        verbose_name_plural = _("Access Controls")
        constraints = [
            models.UniqueConstraint(
                fields=["registered_by", "idempotency_key"],
                name="unique_entry_idempotency_per_operator",
            )
        ]

    def __str__(self) -> str:
        return (
            f"Access #{self.id} - Member #{self.member_id} "
            f"@ Venue #{self.venue_id} ({self.result})"
        )
