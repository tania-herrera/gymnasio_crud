"""Member Model for the gym API."""

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class Member(models.Model):
    """Class representing a member.

    Args:
        models (object): Models class from Django ORM.

    Returns:
        models.Model: Member instance.
    """

    person = models.OneToOneField(
        "api.Person", on_delete=models.PROTECT, verbose_name=_("Person")
    )
    venue = models.ForeignKey(
        "api.Venue", on_delete=models.PROTECT, verbose_name=_("Venue")
    )
    status = models.BooleanField(default=True, verbose_name=_("Enabled/Disabled"))

    class Meta:
        db_table = "member"
        verbose_name = _("Member")
        verbose_name_plural = _("Members")

    def __str__(self):
        return f"{self.person} - {self.venue.name}"

    def clean(self):
        super().clean()
        if self.person_id and not self.person.user_id:
            raise ValidationError(
                {
                    "person": (
                        "A member must be linked to a person with a Django account."
                    )
                }
            )

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)
