import pytest

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from api.models import ContractIdempotency
from tests.test_contract_integrity import create_contract


pytestmark = pytest.mark.django_db


@pytest.fixture
def contract(db):
    return create_contract()


KEY_HASH_1 = "1" * 64
KEY_HASH_2 = "2" * 64
KEY_HASH_FAILED = "3" * 64
FINGERPRINT_A = "a" * 64
FINGERPRINT_B = "b" * 64
FINGERPRINT_C = "c" * 64


@pytest.fixture
def reservation(user):
    return ContractIdempotency.objects.create(
        registered_by=user,
        idempotency_key_hash=KEY_HASH_1,
        request_fingerprint=FINGERPRINT_A,
    )


def test_reservation_can_be_created(reservation):
    reservation.refresh_from_db()

    assert reservation.pk is not None
    assert reservation.idempotency_key_hash == KEY_HASH_1
    assert reservation.request_fingerprint == FINGERPRINT_A
    assert reservation.contract is None
    assert reservation.response is None


def test_same_user_cannot_reserve_same_key_twice(
    reservation,
):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            ContractIdempotency.objects.create(
                registered_by=reservation.registered_by,
                idempotency_key_hash=reservation.idempotency_key_hash,
                request_fingerprint=FINGERPRINT_B,
            )


def test_different_users_can_use_same_key(reservation):
    other_user = get_user_model().objects.create_user(
        username="other-contract-operator",
    )

    second = ContractIdempotency.objects.create(
        registered_by=other_user,
        idempotency_key_hash=reservation.idempotency_key_hash,
        request_fingerprint=FINGERPRINT_B,
    )
    second.refresh_from_db()

    assert second.pk != reservation.pk
    assert second.idempotency_key_hash == KEY_HASH_1
    assert second.request_fingerprint == FINGERPRINT_B
    assert ContractIdempotency.objects.count() == 2


def test_reservation_can_store_complete_result(
    reservation,
    contract,
):
    reservation.contract = contract
    reservation.response = {"id": contract.pk}
    reservation.save()

    reservation.refresh_from_db()

    assert reservation.idempotency_key_hash == KEY_HASH_1
    assert reservation.request_fingerprint == FINGERPRINT_A
    assert reservation.contract_id == contract.pk
    assert reservation.response == {"id": contract.pk}


def test_contract_without_response_is_rejected(
    reservation,
    contract,
):
    reservation.contract = contract

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            reservation.save()


def test_response_without_contract_is_rejected(
    reservation,
):
    reservation.response = {"id": 123}

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            reservation.save()


def test_contract_cannot_have_two_idempotency_records(
    reservation,
    contract,
):
    reservation.contract = contract
    reservation.response = {"id": contract.pk}
    reservation.save()

    with pytest.raises(IntegrityError):
        with transaction.atomic():
            ContractIdempotency.objects.create(
                registered_by=reservation.registered_by,
                idempotency_key_hash=KEY_HASH_2,
                request_fingerprint=FINGERPRINT_B,
                contract=contract,
                response={"id": contract.pk},
            )


def test_linked_contract_is_protected(
    reservation,
    contract,
):
    reservation.contract = contract
    reservation.response = {"id": contract.pk}
    reservation.save()

    with pytest.raises(ProtectedError):
        contract.delete()


def test_registered_user_is_protected(reservation):
    with pytest.raises(ProtectedError):
        reservation.registered_by.delete()


def test_failed_transaction_removes_reservation(user):
    with pytest.raises(RuntimeError):
        with transaction.atomic():
            ContractIdempotency.objects.create(
                registered_by=user,
                idempotency_key_hash=KEY_HASH_FAILED,
                request_fingerprint=FINGERPRINT_C,
            )

            raise RuntimeError("Simulated failure")

    assert not ContractIdempotency.objects.filter(
        registered_by=user,
        idempotency_key_hash=KEY_HASH_FAILED,
    ).exists()
