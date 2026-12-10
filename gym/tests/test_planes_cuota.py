"""Unit and integration tests for US-02: PlanCuota CRUD (CT-02)."""

from decimal import Decimal
from unittest.mock import patch

import pytest
from django.contrib.auth.models import User
from ninja.testing import TestClient

from api.api import api
from api.auth import _create_token
from api.models import PlanCuota


@pytest.fixture
def auth_headers(db):
    """Create an authenticated user and return Bearer JWT headers."""
    user = User.objects.create_user(
        username="admin_test",
        email="admin@gym.test",
        password="TestPassword123",
    )
    token = _create_token(user.pk)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def api_client():
    """Return a Ninja TestClient bound to the main API router."""
    return TestClient(api)


@pytest.mark.django_db
def test_planes_requieren_autenticacion(api_client):
    """Sin cabecera Authorization JWT debe devolver 401."""
    response = api_client.get("/planes-cuota/")
    assert response.status_code == 401


@pytest.mark.django_db
def test_crear_plan_cuota_valido(api_client, auth_headers):
    """Crear un plan válido devuelve 201 y lo deja activo por defecto."""
    payload = {
        "nombre": "Trimestral Pago Único",
        "duracion_meses": 3,
        "precio": "120.00",
        "frecuencia_pago": "pago_unico",
    }
    response = api_client.post("/planes-cuota/", json=payload, headers=auth_headers)
    assert response.status_code == 201
    data = response.json()
    assert data["plan_cuota_id"] >= 1
    assert data["nombre"] == "Trimestral Pago Único"
    assert data["duracion_meses"] == 3
    assert Decimal(data["precio"]) == Decimal("120.00")
    assert data["frecuencia_pago"] == "pago_unico"
    assert data["activo"] is True


@pytest.mark.django_db
@pytest.mark.parametrize(
    "payload",
    [
        {
            "nombre": "   ",
            "duracion_meses": 1,
            "precio": "30.00",
            "frecuencia_pago": "pago_mensual",
        },
        {
            "nombre": "Duración Cero",
            "duracion_meses": 0,
            "precio": "30.00",
            "frecuencia_pago": "pago_mensual",
        },
        {
            "nombre": "Precio Negativo",
            "duracion_meses": 1,
            "precio": "-10.00",
            "frecuencia_pago": "pago_mensual",
        },
        {
            "nombre": "Frecuencia Inválida",
            "duracion_meses": 1,
            "precio": "30.00",
            "frecuencia_pago": "semanal",
        },
    ],
)
def test_crear_plan_datos_invalidos_devuelve_422(api_client, auth_headers, payload):
    """Datos fuera de contrato deben rechazarse con 422 Unprocessable Entity."""
    response = api_client.post("/planes-cuota/", json=payload, headers=auth_headers)
    assert response.status_code == 422


@pytest.mark.django_db
def test_crear_plan_nombre_duplicado_devuelve_409(api_client, auth_headers):
    """No se permiten dos planes con el mismo nombre (insensible a mayúsculas)."""
    PlanCuota.objects.create(
        nombre="Anual VIP",
        duracion_meses=12,
        precio=Decimal("450.00"),
        frecuencia_pago="pago_unico",
    )
    payload = {
        "nombre": "anual vip",
        "duracion_meses": 12,
        "precio": "40.00",
        "frecuencia_pago": "pago_mensual",
    }
    response = api_client.post("/planes-cuota/", json=payload, headers=auth_headers)
    assert response.status_code == 409


@pytest.mark.django_db
def test_listar_y_filtrar_planes_por_activo(api_client, auth_headers):
    """Permite listar todos los planes o filtrar por estado activo/inactivo."""
    PlanCuota.objects.create(
        nombre="Mensual Activo",
        duracion_meses=1,
        precio=Decimal("39.90"),
        frecuencia_pago="pago_mensual",
        activo=True,
    )
    PlanCuota.objects.create(
        nombre="Mensual Antiguo",
        duracion_meses=1,
        precio=Decimal("29.90"),
        frecuencia_pago="pago_mensual",
        activo=False,
    )

    resp_all = api_client.get("/planes-cuota/", headers=auth_headers)
    assert resp_all.status_code == 200
    assert len(resp_all.json()) == 2

    resp_activos = api_client.get("/planes-cuota/?activo=true", headers=auth_headers)
    assert resp_activos.status_code == 200
    assert [p["nombre"] for p in resp_activos.json()] == ["Mensual Activo"]

    resp_inactivos = api_client.get("/planes-cuota/?activo=false", headers=auth_headers)
    assert resp_inactivos.status_code == 200
    assert [p["nombre"] for p in resp_inactivos.json()] == ["Mensual Antiguo"]


@pytest.mark.django_db
def test_consultar_y_404_plan_inexistente(api_client, auth_headers):
    """Consultar un ID existente devuelve 200; uno inexistente devuelve 404."""
    plan = PlanCuota.objects.create(
        nombre="Mensual Básico",
        duracion_meses=1,
        precio=Decimal("35.00"),
        frecuencia_pago="pago_mensual",
    )
    ok_resp = api_client.get(
        f"/planes-cuota/{plan.plan_cuota_id}", headers=auth_headers
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["nombre"] == "Mensual Básico"

    not_found = api_client.get("/planes-cuota/999999", headers=auth_headers)
    assert not_found.status_code == 404


@pytest.mark.django_db
def test_actualizar_plan_sin_contrataciones(api_client, auth_headers):
    """Sin contrataciones asociadas se pueden modificar todos los campos."""
    plan = PlanCuota.objects.create(
        nombre="Trimestral Base",
        duracion_meses=3,
        precio=Decimal("99.00"),
        frecuencia_pago="pago_unico",
    )
    response = api_client.patch(
        f"/planes-cuota/{plan.plan_cuota_id}",
        json={"nombre": "Trimestral Plus", "precio": "105.50"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["nombre"] == "Trimestral Plus"
    assert Decimal(data["precio"]) == Decimal("105.50")


@pytest.mark.django_db
def test_actualizar_plan_con_contrataciones_protege_condiciones_comerciales(
    api_client, auth_headers
):
    """CT-02 (3.5.3): con contrataciones no permite cambiar precio/duración/frecuencia, pero sí nombre/activo."""
    plan = PlanCuota.objects.create(
        nombre="Anual Histórico",
        duracion_meses=12,
        precio=Decimal("360.00"),
        frecuencia_pago="pago_unico",
    )
    with patch.object(PlanCuota, "tiene_contrataciones", return_value=True):
        conflict = api_client.patch(
            f"/planes-cuota/{plan.plan_cuota_id}",
            json={"precio": "400.00"},
            headers=auth_headers,
        )
        assert conflict.status_code == 409

        ok_nombre = api_client.patch(
            f"/planes-cuota/{plan.plan_cuota_id}",
            json={"nombre": "Anual Histórico (Retirado)", "activo": False},
            headers=auth_headers,
        )
        assert ok_nombre.status_code == 200
        assert ok_nombre.json()["activo"] is False


@pytest.mark.django_db
def test_activar_desactivar_idempotente(api_client, auth_headers):
    """Desactivar dos veces seguidas un plan es idempotente y devuelve 200."""
    plan = PlanCuota.objects.create(
        nombre="Mensual Flexible",
        duracion_meses=1,
        precio=Decimal("42.00"),
        frecuencia_pago="pago_mensual",
        activo=True,
    )
    for _ in range(2):
        resp = api_client.patch(
            f"/planes-cuota/{plan.plan_cuota_id}/estado",
            json={"activo": False},
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["activo"] is False


@pytest.mark.django_db
def test_eliminar_plan_sin_y_con_contrataciones(api_client, auth_headers):
    """Elimina físicamente (204) si no tiene contrataciones; bloquea (409) si las tiene."""
    plan_con_uso = PlanCuota.objects.create(
        nombre="Plan En Uso",
        duracion_meses=1,
        precio=Decimal("30.00"),
        frecuencia_pago="pago_mensual",
    )
    with patch.object(PlanCuota, "tiene_contrataciones", return_value=True):
        resp_conflict = api_client.delete(
            f"/planes-cuota/{plan_con_uso.plan_cuota_id}", headers=auth_headers
        )
        assert resp_conflict.status_code == 409

    plan_libre = PlanCuota.objects.create(
        nombre="Plan Sin Uso",
        duracion_meses=1,
        precio=Decimal("30.00"),
        frecuencia_pago="pago_mensual",
    )
    resp_delete = api_client.delete(
        f"/planes-cuota/{plan_libre.plan_cuota_id}", headers=auth_headers
    )
    assert resp_delete.status_code == 204
    assert not PlanCuota.objects.filter(plan_cuota_id=plan_libre.plan_cuota_id).exists()
