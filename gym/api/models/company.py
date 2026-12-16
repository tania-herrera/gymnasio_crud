"""Company Model for the gym API."""

from django.db import models
from django.utils.translation import gettext_lazy as _
from phonenumber_field.modelfields import PhoneNumberField

from localflavor.es.es_provinces import PROVINCE_CHOICES
from localflavor.es.models import (
    ESIdentityCardNumberField,
    ESPostalCodeField,
)

from api import DEFAULT_COUNTRY_CODE
from api.validators import validate_spanish_cif_format


class Company(models.Model):
    """Class representing a company.

    Args:
        models (object): Models class from Django ORM.

    Returns:
        models.Model: Company instance.
    """

    class Currency(models.TextChoices):
        EUR = "EUR", "Euro (€)"

    name = models.CharField(
        max_length=200,
        verbose_name=_("Legal Name"),
        help_text=_("Enter the legal name of the company."),
    )

    tax_id = ESIdentityCardNumberField(
        unique=True,
        verbose_name=_("CIF/NIF/NIE"),
        help_text=_("Spanish tax identification number."),
        validators=[validate_spanish_cif_format],
    )

    address = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_("Physical Address"),
        help_text=_("Enter the physical address of the company."),
    )

    city = models.CharField(
        max_length=100,
        blank=True,
        verbose_name=_("City"),
        help_text=_("Enter the city where the company is located."),
    )

    province = models.CharField(
        max_length=2,
        verbose_name=_("Province"),
        help_text=_("Select the province where the company is located."),
        choices=PROVINCE_CHOICES,
    )

    zip_code = ESPostalCodeField(
        blank=True,
        verbose_name=_("Zip code"),
        help_text=_("Enter the zip code of the company."),
    )

    phone = PhoneNumberField(
        region=DEFAULT_COUNTRY_CODE,
        blank=True,
        verbose_name=_("Phone number"),
        help_text=_("Enter a Spanish phone number, for example +34 912 345 678."),
    )

    email = models.EmailField(
        blank=True,
        verbose_name=_("Email address"),
        help_text=_("Enter the email address of the company."),
    )

    website = models.URLField(
        blank=True,
        verbose_name=_("Website"),
        help_text=_("Enter the website of the company."),
    )

    currency = models.CharField(
        max_length=3,
        choices=Currency.choices,
        default=Currency.EUR,
        editable=False,
        verbose_name=_("Currency"),
        help_text=_("Currency used by the company."),
    )

    status = models.BooleanField(
        default=True,
        verbose_name=_("Enabled/Disabled"),
        help_text=_("Enable or disable the company."),
    )

    class Meta:
        db_table = "company"
        ordering = ["name"]
        verbose_name = _("Company")
        verbose_name_plural = _("Companies")

    def __str__(self):
        return f"{self.name} ({self.tax_id})"
