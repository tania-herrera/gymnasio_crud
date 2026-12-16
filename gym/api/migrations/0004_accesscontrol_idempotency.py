# Idempotent access attempts are protected by a database uniqueness constraint.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("api", "0003_accesscontrol")]

    operations = [
        migrations.AddField(
            model_name="accesscontrol",
            name="idempotency_key",
            field=models.CharField(blank=True, max_length=255, null=True),
        ),
        migrations.AddField(
            model_name="accesscontrol",
            name="request_fingerprint",
            field=models.CharField(blank=True, max_length=64, null=True),
        ),
        migrations.AddField(
            model_name="accesscontrol",
            name="denial_detail",
            field=models.TextField(blank=True, null=True),
        ),
        migrations.AddConstraint(
            model_name="accesscontrol",
            constraint=models.UniqueConstraint(
                fields=("registered_by", "idempotency_key"),
                name="unique_entry_idempotency_per_operator",
            ),
        ),
    ]
