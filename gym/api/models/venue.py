"""Venue Model for the gym API."""

from django.db import models
from django.utils.translation import gettext_lazy as _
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
        verbose_name=_("Company"),
        help_text=_("Select the company to which this venue belongs."),
    )

    name = models.CharField(
        max_length=200,
        verbose_name=_("Nombre"),
        help_text=_("Enter the name of the venue."),
    )

    address = models.CharField(
        max_length=255,
        blank=True,
        verbose_name=_("Physical Address"),
        help_text=_("Enter the physical address of the venue."),
    )

    city = models.CharField(
        max_length=100,
        blank=True,
        verbose_name=_("City"),
        help_text=_("Enter the city where the venue is located."),
    )

    province = models.CharField(
        max_length=2,
        verbose_name=_("Province"),
        help_text=_("Select the province where the venue is located."),
        choices=PROVINCE_CHOICES,
    )

    zip_code = ESPostalCodeField(
        blank=True,
        verbose_name=_("Zip code"),
        help_text=_("Enter the zip code of the venue."),
    )

    email = models.EmailField(
        blank=True,
        verbose_name=_("Email address"),
        help_text=_("Enter the email address of the venue."),
    )

    phone = PhoneNumberField(
        region=DEFAULT_COUNTRY_CODE,
        blank=True,
        verbose_name=_("Phone number"),
        help_text=_("Enter a Spanish phone number, for example +34 912 345 678."),
    )

    status = models.BooleanField(
        default=True,
        verbose_name=_("Enabled/Disabled"),
        help_text=_("Enable or disable the venue."),
    )

    class Meta:
        db_table = "venue"
        ordering = ["name"]
        verbose_name = _("Venue")
        verbose_name_plural = _("Venues")

    def __str__(self):
        return f"{self.name} ({self.company_id.name})"
