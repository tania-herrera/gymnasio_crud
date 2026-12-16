"""Register Models into the Django Admin site for the gym API."""

from django.contrib import admin
from django.contrib.auth.models import Group, User  # noqa: F401 — registered by auth

from api.models import Company, Venue, InstalmentPlan, AccessControl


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


@admin.register(AccessControl)
class AccessControlAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "member",
        "venue",
        "registered_by",
        "access_method",
        "access_date",
        "result",
    )
    list_filter = ("result", "access_method", "venue")
    search_fields = (
        "member__person__dni_nie",
        "member__person__first_name",
        "member__person__last_name",
    )
    ordering = ("-access_date", "-id")


@admin.register(InstalmentPlan)
class InstalmentPlanAdmin(admin.ModelAdmin):
    list_display = ("name", "duration", "price", "status")
    list_filter = ("status",)
    search_fields = ("name",)
    ordering = ("id",)
