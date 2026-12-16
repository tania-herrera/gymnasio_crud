"""Move the Django account relation from Member to Person."""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def check_members_without_accounts(apps, schema_editor):
    Member = apps.get_model("api", "Member")
    database = schema_editor.connection.alias

    members_without_accounts = Member.objects.using(database).filter(user__isnull=True)
    if members_without_accounts.exists():
        raise RuntimeError(
            "Cannot move Member.user to Person.user: existing members without "
            "a Django account must be resolved before applying this migration."
        )


def move_member_accounts_to_person(apps, schema_editor):
    Member = apps.get_model("api", "Member")
    Person = apps.get_model("api", "Person")
    database = schema_editor.connection.alias

    for member in Member.objects.using(database).all().iterator():
        Person.objects.using(database).filter(pk=member.person_id).update(
            user_id=member.user_id
        )


def check_people_without_member(apps, schema_editor):
    Person = apps.get_model("api", "Person")
    database = schema_editor.connection.alias

    people_without_member = Person.objects.using(database).filter(
        user__isnull=False,
        member__isnull=True,
    )
    if people_without_member.exists():
        raise RuntimeError(
            "Cannot reverse this migration without losing account links: "
            "some Person records with Django accounts do not have a Member profile."
        )


def restore_member_accounts(apps, schema_editor):
    Member = apps.get_model("api", "Member")
    Person = apps.get_model("api", "Person")
    database = schema_editor.connection.alias

    for member in Member.objects.using(database).all().iterator():
        person = Person.objects.using(database).get(pk=member.person_id)
        if person.user_id is not None:
            Member.objects.using(database).filter(pk=member.pk).update(
                user_id=person.user_id
            )


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunPython(
            check_members_without_accounts,
            migrations.RunPython.noop,
        ),
        migrations.AddField(
            model_name="person",
            name="user",
            field=models.OneToOneField(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="person",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.RunPython(
            move_member_accounts_to_person,
            restore_member_accounts,
        ),
        migrations.RemoveField(
            model_name="member",
            name="user",
        ),
        migrations.RunPython(
            migrations.RunPython.noop,
            check_people_without_member,
        ),
    ]
