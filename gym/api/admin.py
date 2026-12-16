"""Register Models into the Django Admin site for the gym API."""

from django.contrib import admin
from django.contrib.auth.models import Group, User  # noqa: F401 — registered by auth

from api.models import Company, InstalmentPlan, Member, Person, Venue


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


@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name", "dni_nie", "email", "phone", "status")
    list_filter = ("status",)
    search_fields = ("first_name", "last_name", "dni_nie", "email")
    ordering = ("last_name", "first_name")


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ("person", "venue", "status")
    list_filter = ("venue", "status")
    search_fields = ("person__first_name", "person__last_name", "person__dni_nie")
    list_select_related = ("person", "venue")
    ordering = ("person__last_name", "person__first_name")


@admin.register(InstalmentPlan)
class InstalmentPlanAdmin(admin.ModelAdmin):
    list_display = ("name", "duration", "price", "status")
    list_filter = ("status",)
    search_fields = ("name",)
    ordering = ("id",)
