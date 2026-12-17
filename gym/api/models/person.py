"""Person Model for the gym API."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class Person(models.Model):
    """Class representing a person.

    Args:
        models (object): Models class from Django ORM.

    Returns:
        models.Model: Person instance.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,  # evita eliminar la cuenta asociada a una persona
        null=True,
        blank=True,  # una persona sin acceso al sistema puede no tener cuenta
        related_name="person",
        verbose_name=_("User account"),
    )
    dni_nie = models.CharField(max_length=20, unique=True, verbose_name=_("DNI/NIE"))
    first_name = models.CharField(max_length=100, verbose_name=_("First name"))
    last_name = models.CharField(max_length=150, verbose_name=_("Last name"))
    date_of_birth = models.DateField(verbose_name=_("Date of birth"))
    address = models.CharField(
        max_length=255, blank=True, verbose_name=_("Physical Address")
    )
    email = models.EmailField(verbose_name=_("Email address"))
    phone = models.CharField(max_length=30, blank=True, verbose_name=_("Phone number"))
    status = models.BooleanField(default=True, verbose_name=_("Enabled/Disabled"))

    class Meta:
        db_table = "person"
        verbose_name = _("Person")
        verbose_name_plural = _("Persons")

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.dni_nie})"

    def clean(self):
        super().clean()
        if self.pk and self.user_id is None:
            from api.models.member import Member

            if Member.objects.filter(person_id=self.pk).exists():
                raise ValidationError(
                    {
                        "user": (
                            "A person with a member profile must remain linked "
                            "to a Django account."
                        )
                    }
                )

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)
