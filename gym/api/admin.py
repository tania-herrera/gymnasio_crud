"""Register Models into the Django Admin site for the gym API."""

from django.contrib import admin

from api.models import Company, Venue

admin.site.register(Company)
admin.site.register(Venue)
