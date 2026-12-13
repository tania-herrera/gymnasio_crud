"""Django admin configuration for Gym REST API models."""

from django.contrib import admin

from .models import InstalmentPlan


@admin.register(InstalmentPlan)
class InstalmentPlanAdmin(admin.ModelAdmin):
    """Admin view for InstalmentPlan."""

    list_display = ("id", "name", "duration", "price", "payment_frequency", "status")
    list_filter = ("status", "payment_frequency")
    search_fields = ("name",)
    ordering = ("id",)
