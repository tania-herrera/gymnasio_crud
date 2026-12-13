"""Django admin configuration for Gym REST API models."""

from django.contrib import admin

from .models import Company, Member, MemberEntry, Person, Venue


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "tax_id", "currency", "status")


@admin.register(Venue)
class VenueAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "company", "city", "status")


@admin.register(Person)
class PersonAdmin(admin.ModelAdmin):
    list_display = ("id", "dni_nie", "first_name", "last_name", "status")
    search_fields = ("dni_nie", "first_name", "last_name")


@admin.register(Member)
class MemberAdmin(admin.ModelAdmin):
    list_display = ("id", "person", "venue", "status")
    list_filter = ("status", "venue")


@admin.register(MemberEntry)
class MemberEntryAdmin(admin.ModelAdmin):
    list_display = ("id", "member", "venue", "entry_datetime")
    list_filter = ("venue",)
