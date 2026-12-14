"""Company Model for the gym API."""

from django.db import models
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
        verbose_name="Legal Name",
        help_text="Enter the legal name of the company.",
    )

    tax_id = ESIdentityCardNumberField(
        unique=True,
        verbose_name="CIF/NIF/NIE",
        help_text="Spanish tax identification number.",
        validators=[validate_spanish_cif_format],
    )

    address = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Physical Address",
        help_text="Enter the physical address of the company.",
    )

    city = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="City",
        help_text="Enter the city where the company is located.",
    )

    province = models.CharField(
        max_length=2,
        verbose_name="Province",
        help_text="Select the province where the company is located.",
        choices=PROVINCE_CHOICES,
    )

    zip_code = ESPostalCodeField(
        blank=True,
        verbose_name="Zip code",
        help_text="Enter the zip code of the company.",
    )

    phone = PhoneNumberField(
        region=DEFAULT_COUNTRY_CODE,
        blank=True,
        verbose_name="Phone number",
        help_text="Enter a Spanish phone number, for example +34 912 345 678.",
    )

    email = models.EmailField(
        blank=True,
        verbose_name="Email address",
        help_text="Enter the email address of the company.",
    )

    website = models.URLField(
        blank=True,
        verbose_name="Website",
        help_text="Enter the website of the company.",
    )

    currency = models.CharField(
        max_length=3,
        choices=Currency.choices,
        default=Currency.EUR,
        editable=False,
        verbose_name="Currency",
        help_text="Currency used by the company.",
    )

    status = models.BooleanField(
        default=True,
        verbose_name="Enabled/Disabled",
        help_text="Enable or disable the company.",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Company"
        verbose_name_plural = "Companies"

    def __str__(self):
        return f"{self.name} ({self.tax_id})"
