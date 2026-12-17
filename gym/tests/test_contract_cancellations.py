"""US-21 schema, HTTP router, security, and OpenAPI tests (independent of US-07 tables)."""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from ninja import NinjaAPI, Router
from ninja.testing import TestClient
from pydantic import ValidationError

from api.models.contract_status import ContractStatus
from api.routers.contract_cancellations import (
    is_admin_operator,
    register_contract_cancellations,
)
from api.schemas.contract_cancellations import (
    ContractCancellationEventOut,
    ContractCancellationIn,
)
from api.schemas.member_contracts import ContractCancellationOut


@dataclass
class FakeEvent:
    pk: int
    contract_id: int
    status: str
    changed_at: datetime
    observation: str = ""


class InMemoryCancellationStore:
    """In-memory store injected into the HTTP router for unit-level API tests."""

    def __init__(self, contracts=None, events=None):
        self.contracts = dict(contracts or {})
        self.events = {cid: list(evts) for cid, evts in (events or {}).items()}
        self.lookup_calls = 0

    @contextmanager
    def transaction(self):
        snapshot = {cid: list(evts) for cid, evts in self.events.items()}
        try:
            yield
        except Exception:
            self.events = snapshot
            raise

    def get_contract_for_update(self, contract_id: int):
        self.lookup_calls += 1
        return self.contracts.get(contract_id)

    def get_latest_status_event(self, contract_id: int):
        evts = self.events.get(contract_id, [])
        if not evts:
            return None
        return max(evts, key=lambda event: (event.changed_at, event.pk))

    def create_cancellation_event(self, *, contract, changed_at, observation):
        evts = self.events.setdefault(contract.pk, [])
        next_pk = max((event.pk for event in evts), default=0) + 1
        event = FakeEvent(
            pk=next_pk,
            contract_id=contract.pk,
            status=ContractStatus.CANCELLED,
            changed_at=changed_at,
            observation=observation,
        )
        evts.append(event)
        return event


@pytest.fixture
def clock():
    return datetime(2026, 12, 16, 15, 30, tzinfo=timezone.utc)


@pytest.fixture
def api_setup(clock):
    contract = SimpleNamespace(
        pk=25,
        start_date=clock - timedelta(days=5),
        end_date=clock + timedelta(days=25),
    )
    store = InMemoryCancellationStore(
        contracts={25: contract},
        events={
            25: [
                FakeEvent(
                    pk=1,
                    contract_id=25,
                    status=ContractStatus.ACTIVE,
                    changed_at=clock - timedelta(days=5),
                )
            ]
        },
    )
    router = Router()
    register_contract_cancellations(
        router,
        contract_model=None,
        history_model=None,
        can_cancel=lambda user: user == "admin",
        store_factory=lambda: store,
        now_provider=lambda: clock,
    )
    return TestClient(router), store, clock


def test_output_schema_reuses_us09_contract_cancellation_out():
    assert issubclass(ContractCancellationEventOut, ContractCancellationOut)
    payload = ContractCancellationEventOut(
        id=9,
        contract_id=25,
        status=ContractStatus.CANCELLED,
        changed_at=datetime(2026, 12, 16, 15, 30, tzinfo=timezone.utc),
        observation="Solicitud del socio",
    )
    dumped = payload.model_dump(mode="json")
    assert dumped == {
        "id": 9,
        "contract_id": 25,
        "status": "cancelled",
        "changed_at": "2026-12-16T15:30:00Z",
        "observation": "Solicitud del socio",
    }
    us09_view = ContractCancellationOut.model_validate(
        {"changed_at": dumped["changed_at"], "observation": dumped["observation"]}
    )
    assert us09_view.observation == "Solicitud del socio"


@pytest.mark.parametrize("observation", ["", "   ", "\t\n"])
def test_input_schema_rejects_blank_observation(observation):
    with pytest.raises(ValidationError, match="observation"):
        ContractCancellationIn(observation=observation)


def test_input_schema_strips_outer_whitespace():
    parsed = ContractCancellationIn(observation="  Cambio de plan  ")
    assert parsed.observation == "Cambio de plan"


def test_default_admin_policy():
    assert is_admin_operator(
        SimpleNamespace(is_active=True, is_staff=True, is_superuser=False)
    )
    assert is_admin_operator(
        SimpleNamespace(is_active=True, is_staff=False, is_superuser=True)
    )
    assert not is_admin_operator(
        SimpleNamespace(is_active=True, is_staff=False, is_superuser=False)
    )
    assert not is_admin_operator(
        SimpleNamespace(is_active=False, is_staff=True, is_superuser=True)
    )
    assert not is_admin_operator(None)


def test_post_cancels_active_contract_and_replays_idempotently(api_setup):
    client, store, clock = api_setup

    first = client.post(
        "/25/cancellations",
        json={"observation": "  Solicitud del socio  "},
        auth="admin",
    )
    assert first.status_code == 201
    assert first.json() == {
        "id": 2,
        "contract_id": 25,
        "status": "cancelled",
        "changed_at": "2026-12-16T15:30:00Z",
        "observation": "Solicitud del socio",
    }

    replay = client.post(
        "/25/cancellations",
        json={"observation": "Solicitud del socio"},
        auth="admin",
    )
    assert replay.status_code == 200
    assert replay.json() == first.json()
    assert len(store.events[25]) == 2


def test_post_conflict_on_incompatible_retry_preserves_original(api_setup):
    client, store, _ = api_setup
    first = client.post(
        "/25/cancellations",
        json={"observation": "Solicitud del socio"},
        auth="admin",
    )
    assert first.status_code == 201

    conflict = client.post(
        "/25/cancellations",
        json={"observation": "Error administrativo"},
        auth="admin",
    )
    assert conflict.status_code == 409
    assert "detail" in conflict.json()
    assert len(store.events[25]) == 2
    assert store.events[25][-1].observation == "Solicitud del socio"


def test_auth_and_authorization_checked_before_lookup(api_setup):
    client, store, _ = api_setup

    unauthenticated = client.post(
        "/999/cancellations",
        json={"observation": "Motivo"},
    )
    assert unauthenticated.status_code == 401
    assert store.lookup_calls == 0

    forbidden = client.post(
        "/999/cancellations",
        json={"observation": "Motivo"},
        auth="regular-user",
    )
    assert forbidden.status_code == 403
    assert store.lookup_calls == 0

    missing = client.post(
        "/999/cancellations",
        json={"observation": "Motivo"},
        auth="admin",
    )
    assert missing.status_code == 404
    assert store.lookup_calls == 1


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/0/cancellations", {"observation": "Motivo"}),
        ("/-5/cancellations", {"observation": "Motivo"}),
        ("/abc/cancellations", {"observation": "Motivo"}),
        ("/25/cancellations", {}),
        ("/25/cancellations", {"observation": ""}),
        ("/25/cancellations", {"observation": "   "}),
        ("/25/cancellations", {"observation": None}),
    ],
)
def test_invalid_inputs_return_422(api_setup, path, body):
    client, store, _ = api_setup
    response = client.post(path, json=body, auth="admin")
    assert response.status_code == 422
    assert store.lookup_calls == 0


@pytest.mark.parametrize(
    "status",
    [ContractStatus.PENDING_PAYMENT, ContractStatus.EXPIRED],
)
def test_disallowed_contract_status_returns_409(api_setup, status):
    client, store, clock = api_setup
    store.events[25] = [
        FakeEvent(
            pk=1,
            contract_id=25,
            status=status,
            changed_at=clock - timedelta(hours=1),
        )
    ]

    response = client.post(
        "/25/cancellations",
        json={"observation": "Motivo"},
        auth="admin",
    )
    assert response.status_code == 409


def test_inconsistency_returns_safe_500_without_leaking_observation(api_setup, caplog):
    client, store, _ = api_setup
    store.events[25] = []
    secret_reason = "private-member-cancellation-reason-xyz"

    response = client.post(
        "/25/cancellations",
        json={"observation": secret_reason},
        auth="admin",
    )

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "Contract cancellation inconsistency" in caplog.text
    assert secret_reason not in caplog.text


def test_openapi_documents_route_body_and_responses():
    api = NinjaAPI()
    router = Router(tags=["Contracts"])
    register_contract_cancellations(router, contract_model=None, history_model=None)
    api.add_router("/contracts", router)

    schema = api.get_openapi_schema(path_prefix="/api")
    op = schema["paths"]["/api/contracts/{contract_id}/cancellations"]["post"]
    assert {str(code) for code in op["responses"]} >= {
        "200",
        "201",
        "401",
        "403",
        "404",
        "409",
        "422",
        "500",
    }
    assert "requestBody" in op
