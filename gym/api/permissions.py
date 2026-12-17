"""Shared three-layer authorization helpers for the Gym REST API.

Separates:
1. Authentication / active user checks (`is_active_user`)
2. Functional role + Django permission checks (`has_operator_perm`, `has_admin_perm`)
3. Object-level ownership checks via User <-> Person <-> Member (`is_member_owner`)
"""

from typing import Any

from api.models import Member

OPERATOR_GROUPS = ("Empleados", "Administrador")
ADMIN_GROUPS = ("Administrador",)


def is_active_user(user: Any) -> bool:
    """Return True when ``user`` is a non-null active account."""
    return bool(user is not None and getattr(user, "is_active", False))


def is_operator(user: Any) -> bool:
    """Return True for active superusers or members of Empleados/Administrador."""
    if not is_active_user(user):
        return False
    if getattr(user, "is_superuser", False):
        return True
    return user.groups.filter(name__in=OPERATOR_GROUPS).exists()


def is_admin(user: Any) -> bool:
    """Return True for active superusers or members of Administrador."""
    if not is_active_user(user):
        return False
    if getattr(user, "is_superuser", False):
        return True
    return user.groups.filter(name__in=ADMIN_GROUPS).exists()


def has_operator_perm(user: Any, perm: str) -> bool:
    """Return True when an active operator/admin holds ``perm``."""
    return is_operator(user) and bool(user.has_perm(perm))


def has_admin_perm(user: Any, perm: str) -> bool:
    """Return True when an active administrator/superuser holds ``perm``."""
    return is_admin(user) and bool(user.has_perm(perm))


def is_member_owner(user: Any, member_id: int) -> bool:
    """Return True when ``user`` owns ``member_id`` via Person.user -> Member.person."""
    if not is_active_user(user):
        return False
    return Member.objects.filter(pk=member_id, person__user_id=user.pk).exists()


def can_access_member_resource(user: Any, member_id: int, perm: str) -> bool:
    """Authorize operators for any member, or members strictly for their own ID."""
    if not is_active_user(user):
        return False
    if has_operator_perm(user, perm):
        return True
    return bool(user.has_perm(perm) and is_member_owner(user, member_id))
