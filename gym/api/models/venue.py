"""Venue Model for the gym API."""

from django.db import models
from phonenumber_field.modelfields import PhoneNumberField

from localflavor.es.es_provinces import PROVINCE_CHOICES
from localflavor.es.models import (
    ESPostalCodeField,
)

from api import DEFAULT_COUNTRY_CODE
from api.models.company import Company


class Venue(models.Model):
    """Class representing a venue.

    Args:
        models (object): Models class from Django ORM.

    Returns:
        models.Model: Venue instance.
    """

    company_id = models.OneToOneField(
        Company,
        on_delete=models.CASCADE,
        verbose_name="Company",
        help_text="Select the company to which this venue belongs.",
    )

    name = models.CharField(
        max_length=200,
        verbose_name="Name",
        help_text="Enter the name of the venue.",
    )

    address = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Physical Address",
        help_text="Enter the physical address of the venue.",
    )

    city = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="City",
        help_text="Enter the city where the venue is located.",
    )

    province = models.CharField(
        max_length=2,
        verbose_name="Province",
        help_text="Select the province where the venue is located.",
        choices=PROVINCE_CHOICES,
    )

    zip_code = ESPostalCodeField(
        blank=True,
        verbose_name="Zip code",
        help_text="Enter the zip code of the venue.",
    )

    email = models.EmailField(
        blank=True,
        verbose_name="Email address",
        help_text="Enter the email address of the venue.",
    )

    phone = PhoneNumberField(
        region=DEFAULT_COUNTRY_CODE,
        blank=True,
        verbose_name="Phone number",
        help_text="Enter a Spanish phone number, for example +34 912 345 678.",
    )

    status = models.BooleanField(
        default=True,
        verbose_name="Enabled/Disabled",
        help_text="Enable or disable the venue.",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Venue"
        verbose_name_plural = "Venues"

    def __str__(self):
        return f"{self.name} ({self.company_id.name})"
