"""Validators for the gym API."""

import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _


def validate_spanish_cif_format(value):
    """Valdates the format of a Spanish CIF (Código de Identificación Fiscal).

    Args:
        value (str): Value to be validated.

    Raises:
        ValidationError: Message indicating that the value is not a valid Spanish CIF.
    """
    value = value.replace(" ", "").replace("-", "").upper()

    if not re.fullmatch(r"[ABCDEFGHJNPQRSUVW]\d{7}[0-9A-J]", value):
        raise ValidationError(_("Enter a valid Spanish CIF."))
