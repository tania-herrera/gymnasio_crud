"""Reconcile the independent access-control and company/venue migrations."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0004_accesscontrol_idempotency"),
        ("api", "0004_alter_company_table_alter_venue_table"),
    ]

    operations = []
