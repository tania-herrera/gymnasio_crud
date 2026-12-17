"""Management command: create the system's initial user groups with permissions."""

from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand

from api.models import (
    AccessControl,
    Company,
    Contract,
    ContractStatusHistory,
    InstalmentPlan,
    Member,
    Payment,
    Person,
    Venue,
)

# Permissions: (action, model_class)
_VIEW = "view"
_ADD = "add"
_CHANGE = "change"
_DELETE = "delete"

GROUPS = [
    {
        "name": "Socios",
        "permissions": [
            (_VIEW, Member),
            (_VIEW, Contract),
            (_VIEW, Payment),
            (_VIEW, InstalmentPlan),
            (_VIEW, Venue),
            (_VIEW, Company),
            (_VIEW, AccessControl),
        ],
    },
    {
        "name": "Empleados",
        "permissions": [
            (_VIEW, Company),
            (_VIEW, Venue),
            (_ADD, Member),
            (_VIEW, Member),
            (_CHANGE, Member),
            (_ADD, Person),
            (_VIEW, Person),
            (_CHANGE, Person),
            (_ADD, Contract),
            (_VIEW, Contract),
            (_CHANGE, Contract),
            (_VIEW, ContractStatusHistory),
            (_VIEW, Payment),
            (_ADD, AccessControl),
            (_VIEW, AccessControl),
            (_VIEW, InstalmentPlan),
        ],
    },
    {
        "name": "Administrador",
        "permissions": [
            (_ADD, Company),
            (_VIEW, Company),
            (_CHANGE, Company),
            (_DELETE, Company),
            (_ADD, Venue),
            (_VIEW, Venue),
            (_CHANGE, Venue),
            (_DELETE, Venue),
            (_ADD, InstalmentPlan),
            (_VIEW, InstalmentPlan),
            (_CHANGE, InstalmentPlan),
            (_DELETE, InstalmentPlan),
            (_ADD, Member),
            (_VIEW, Member),
            (_CHANGE, Member),
            (_DELETE, Member),
            (_ADD, Person),
            (_VIEW, Person),
            (_CHANGE, Person),
            (_DELETE, Person),
            (_ADD, Contract),
            (_VIEW, Contract),
            (_CHANGE, Contract),
            (_DELETE, Contract),
            (_ADD, ContractStatusHistory),
            (_VIEW, ContractStatusHistory),
            (_CHANGE, ContractStatusHistory),
            (_DELETE, ContractStatusHistory),
            (_ADD, Payment),
            (_VIEW, Payment),
            (_CHANGE, Payment),
            (_DELETE, Payment),
            (_ADD, AccessControl),
            (_VIEW, AccessControl),
            (_CHANGE, AccessControl),
            (_DELETE, AccessControl),
        ],
    },
]


class Command(BaseCommand):
    help = "Create the system's initial user groups: Socios, Empleados, Administrador."

    def handle(self, *args, **options):
        for group_data in GROUPS:
            group, created = Group.objects.get_or_create(name=group_data["name"])
            action = "created" if created else "updated"

            permissions = []
            for codename_prefix, model_class in group_data["permissions"]:
                ct = ContentType.objects.get_for_model(model_class)
                codename = f"{codename_prefix}_{ct.model}"
                try:
                    perm = Permission.objects.get(content_type=ct, codename=codename)
                    permissions.append(perm)
                except Permission.DoesNotExist:
                    self.stdout.write(
                        self.style.WARNING(f"  ⚠ Permission not found: {codename}")
                    )

            group.permissions.set(permissions)

            label = self.style.SUCCESS("  ✓") if created else "  ·"
            self.stdout.write(
                f"{label} Group '{group_data['name']}' {action} "
                f"({len(permissions)} permissions)"
            )
