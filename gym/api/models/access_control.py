"""AccessControl model for manual member entry logging (US-14 / CT-06)."""

from django.conf import settings
from django.db import models
from django.utils import timezone


class AccessControl(models.Model):
    """Audit log recording each manual access attempt of an identified member."""

    class AccessMethod(models.TextChoices):
        MANUAL = "manual", "Manual"

    class AccessResult(models.TextChoices):
        ALLOWED = "allowed", "Allowed"
        DENIED = "denied", "Denied"

    member = models.ForeignKey(
        "api.Member",
        on_delete=models.PROTECT,
        related_name="access_controls",
    )
    registered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="registered_access_controls",
    )
    venue = models.ForeignKey(
        "api.Venue",
        on_delete=models.PROTECT,
        related_name="access_controls",
    )
    access_method = models.CharField(
        max_length=20,
        choices=AccessMethod.choices,
        default=AccessMethod.MANUAL,
    )
    access_date = models.DateTimeField(default=timezone.now)
    result = models.CharField(
        max_length=20,
        choices=AccessResult.choices,
    )
    idempotency_key = models.CharField(max_length=255, null=True, blank=True)
    request_fingerprint = models.CharField(max_length=64, null=True, blank=True)
    denial_detail = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "access_control"
        ordering = ["-access_date", "-id"]
        verbose_name = "Access Control"
        verbose_name_plural = "Access Controls"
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
