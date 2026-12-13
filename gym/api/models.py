# """Database models for the Gym REST API."""

from django.conf import settings
from django.db import models


class Company(models.Model):
    """Legal company operating one or more gym venues."""

    name = models.CharField(max_length=150)
    tax_id = models.CharField(max_length=20, unique=True)
    address = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    province = models.CharField(max_length=100, blank=True, default="")
    zip_code = models.CharField(max_length=20, blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    website = models.URLField(blank=True, default="")
    currency = models.CharField(max_length=3, default="EUR")
    status = models.BooleanField(default=True)

    class Meta:
        db_table = "company"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.name} ({self.tax_id})"


class Venue(models.Model):
    """Physical gym venue belonging to a company."""

    company = models.ForeignKey(
        Company, on_delete=models.PROTECT, related_name="venues"
    )
    name = models.CharField(max_length=150)
    address = models.CharField(max_length=255, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    province = models.CharField(max_length=100, blank=True, default="")
    zip_code = models.CharField(max_length=20, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")
    status = models.BooleanField(default=True)

    class Meta:
        db_table = "venue"
        ordering = ["id"]

    def __str__(self) -> str:
        return self.name


class Person(models.Model):
    """Normalized personal data shared by members and employees."""

    dni_nie = models.CharField(max_length=20, unique=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=150)
    date_of_birth = models.DateField(null=True, blank=True)
    phone = models.CharField(max_length=30, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    address = models.CharField(max_length=255, blank=True, default="")
    status = models.BooleanField(default=True)

    class Meta:
        db_table = "person"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.first_name} {self.last_name} ({self.dni_nie})"


class Member(models.Model):
    """Gym member profile linked 1:0..1 to a Person and optionally to a Django User."""

    person = models.OneToOneField(
        Person, on_delete=models.PROTECT, related_name="member_profile"
    )
    venue = models.ForeignKey(Venue, on_delete=models.PROTECT, related_name="members")
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="member_profile",
    )
    status = models.BooleanField(default=True)

    class Meta:
        db_table = "member"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"Member #{self.id} - {self.person}"


class MemberEntry(models.Model):
    """Gym access entry log recording when a member enters a specific venue."""

    member = models.ForeignKey(Member, on_delete=models.PROTECT, related_name="entries")
    venue = models.ForeignKey(
        Venue, on_delete=models.PROTECT, related_name="member_entries"
    )
    entry_datetime = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "member_entry"
        ordering = ["-entry_datetime", "-id"]

    def __str__(self) -> str:
        return f"Entry #{self.id} - {self.member} @ {self.venue}"
