"""Database models for Gym REST API."""

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models


class PlanCuota(models.Model):
    """Commercial fee plan offered by the gym (CT-02 · Plan_Cuota)."""

    class FrecuenciaPago(models.TextChoices):
        PAGO_MENSUAL = "pago_mensual", "Pago mensual"
        PAGO_UNICO = "pago_unico", "Pago único"

    plan_cuota_id = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=100, unique=True)
    duracion_meses = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )
    precio = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    frecuencia_pago = models.CharField(
        max_length=20,
        choices=FrecuenciaPago.choices,
    )
    activo = models.BooleanField(default=True)

    class Meta:
        db_table = "plan_cuota"
        ordering = ["plan_cuota_id"]

    def __str__(self) -> str:
        return f"{self.nombre} ({self.duracion_meses}m - {self.frecuencia_pago})"

    def tiene_contrataciones(self) -> bool:
        """Check if the plan is referenced by any Contratacion."""
        related_manager = getattr(self, "contrataciones", None) or getattr(
            self, "contratacion_set", None
        )
        if related_manager is None:
            return False
        return related_manager.exists()
