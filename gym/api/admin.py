from django.contrib import admin
from api.models import PlanCuota


@admin.register(PlanCuota)
class PlanCuotaAdmin(admin.ModelAdmin):
    list_display = (
        "plan_cuota_id",
        "nombre",
        "duracion_meses",
        "frecuencia_pago",
        "precio",
        "activo",
    )
    list_filter = ("activo", "frecuencia_pago")
    search_fields = ("nombre",)
