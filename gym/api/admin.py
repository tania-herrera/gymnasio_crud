"""Register Models into the Django Admin site for the gym API."""

from django.contrib import admin
from django.contrib.auth.models import Group, User  # noqa: F401 — registered by auth

from api.models import Company, InstalmentPlan, Venue


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("name", "tax_id", "city", "province", "currency", "status")
    list_filter = ("city", "province", "status")
    search_fields = ("name", "tax_id")
    ordering = ("-status",)
    readonly_fields = ("currency",)


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ("name", "company_id", "city", "province", "zip_code", "phone")
    list_filter = ("city", "province", "status")
    search_fields = ("name", "company__name")
    ordering = ("-status",)


@admin.register(InstalmentPlan)
class InstalmentPlanAdmin(admin.ModelAdmin):
    list_display = ("name", "duration", "price", "payment_frequency", "status")
    list_filter = ("status", "payment_frequency")
    search_fields = ("name",)
    ordering = ("id",)
