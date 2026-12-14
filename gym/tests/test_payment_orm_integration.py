"""ORM integration tests for US-08 using ephemeral ER-shaped test models.

These models exist only in this test module. They are not registered in
api.models, do not create migrations, and do not become production models.
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import connection, models
from django.utils import timezone

from api.payment_repository import DjangoPaymentStore
from api.payment_service import (
    PaymentConflictError,
    InvalidPaymentDataError,
    PaymentNotAllowedError,
    register_payment,
)


class US08TestVenue(models.Model):
    name = models.CharField(max_length=100)
    status = models.BooleanField(default=True)

    class Meta:
        app_label = "us08_test_support"
        db_table = "test_us08_venue"


class US08TestMember(models.Model):
    status = models.BooleanField(default=True)

    class Meta:
        app_label = "us08_test_support"
        db_table = "test_us08_member"


class US08TestInstalmentPlan(models.Model):
    name = models.CharField(max_length=100)
    duration = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.BooleanField(default=True)

    class Meta:
        app_label = "us08_test_support"
        db_table = "test_us08_instalment_plan"


class US08TestContract(models.Model):
    member = models.ForeignKey(US08TestMember, on_delete=models.PROTECT)
    instalment_plan = models.ForeignKey(
        US08TestInstalmentPlan, on_delete=models.PROTECT
    )
    venue = models.ForeignKey(US08TestVenue, on_delete=models.PROTECT)
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()

    class Meta:
        app_label = "us08_test_support"
        db_table = "test_us08_contract"


class US08TestContractStatusHistory(models.Model):
    contract = models.ForeignKey(US08TestContract, on_delete=models.CASCADE)
    status = models.CharField(max_length=30)
    changed_at = models.DateTimeField()
    observation = models.TextField(blank=True)

    class Meta:
        app_label = "us08_test_support"
        db_table = "test_us08_contract_status_history"
        ordering = ["-changed_at", "-pk"]


class US08TestPayment(models.Model):
    contract = models.OneToOneField(
        US08TestContract,
        on_delete=models.PROTECT,
        related_name="payment",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_date = models.DateTimeField()

    class Meta:
        app_label = "us08_test_support"
        db_table = "test_us08_payment"


TEST_MODELS = (
    US08TestVenue,
    US08TestMember,
    US08TestInstalmentPlan,
    US08TestContract,
    US08TestContractStatusHistory,
    US08TestPayment,
)


@pytest.fixture(scope="module")
def us08_test_schema(django_db_setup, django_db_blocker):
    """Create ER-shaped tables only in pytest's temporary database."""
    with django_db_blocker.unblock():
        with connection.schema_editor() as editor:
            for model in TEST_MODELS:
                editor.create_model(model)

    yield

    with django_db_blocker.unblock():
        with connection.schema_editor() as editor:
            for model in reversed(TEST_MODELS):
                editor.delete_model(model)


@pytest.fixture(autouse=True)
def clean_us08_test_data(us08_test_schema, django_db_blocker):
    """Keep the ephemeral tables isolated between tests."""
    with django_db_blocker.unblock():
        for model in reversed(TEST_MODELS):
            model.objects.all().delete()
        yield


def make_contract(*, price="120.00", status="pending_payment"):
    now = timezone.now()
    venue = US08TestVenue.objects.create(name="Test venue")
    member = US08TestMember.objects.create()
    plan = US08TestInstalmentPlan.objects.create(
        name="Test plan",
        duration=1,
        price=Decimal(price),
    )
    contract = US08TestContract.objects.create(
        member=member,
        instalment_plan=plan,
        venue=venue,
        start_date=now,
        end_date=now + timedelta(days=30),
    )
    history = US08TestContractStatusHistory.objects.create(
        contract=contract,
        status=status,
        changed_at=now,
    )
    return contract, history


def make_payment_date():
    return timezone.now() - timedelta(minutes=1)


def call_register_payment(contract, *, status, amount="120.00", payment_date=None):
    now = timezone.now()
    return register_payment(
        contract=contract,
        current_status=status,
        amount=Decimal(amount),
        payment_date=payment_date or make_payment_date(),
        payment_store=DjangoPaymentStore(US08TestPayment),
        now=now,
    )


def test_register_payment_persists_one_full_payment_with_real_orm():
    contract, history = make_contract()

    payment = call_register_payment(contract, status=history.status)

    assert payment.pk is not None
    assert payment.contract_id == contract.pk
    assert payment.amount == Decimal("120.00")
    assert US08TestPayment.objects.filter(contract_id=contract.pk).count() == 1
    # US-08 records the payment; US-07 owns the status transition.
    history.refresh_from_db()
    assert history.status == "pending_payment"


def test_equivalent_retry_returns_existing_payment_after_status_transition():
    contract, history = make_contract()
    original_date = make_payment_date()
    original = call_register_payment(
        contract,
        status=history.status,
        payment_date=original_date,
    )
    US08TestContractStatusHistory.objects.create(
        contract=contract,
        status="active",
        changed_at=timezone.now(),
    )

    retried = call_register_payment(
        contract,
        status="active",
        payment_date=timezone.now(),
    )

    assert retried.pk == original.pk
    assert retried.payment_date == original_date
    assert US08TestPayment.objects.filter(contract_id=contract.pk).count() == 1
    assert (
        US08TestContractStatusHistory.objects.filter(contract_id=contract.pk).count()
        == 2
    )


def test_incompatible_retry_returns_conflict_and_preserves_original_payment():
    contract, history = make_contract()
    original = call_register_payment(contract, status=history.status)

    with pytest.raises(PaymentConflictError):
        call_register_payment(contract, status=history.status, amount="100.00")

    stored = US08TestPayment.objects.get(contract_id=contract.pk)
    assert stored.pk == original.pk
    assert stored.amount == Decimal("120.00")
    assert US08TestPayment.objects.filter(contract_id=contract.pk).count() == 1


def test_rejects_amount_that_does_not_match_plan_without_persisting_payment():
    contract, history = make_contract()

    with pytest.raises(InvalidPaymentDataError, match="full price"):
        call_register_payment(contract, status=history.status, amount="60.00")

    assert not US08TestPayment.objects.filter(contract_id=contract.pk).exists()


def test_rejects_new_payment_outside_pending_payment_without_persisting():
    contract, history = make_contract(status="cancelled")

    with pytest.raises(PaymentNotAllowedError):
        call_register_payment(contract, status=history.status)

    assert not US08TestPayment.objects.filter(contract_id=contract.pk).exists()


def test_contract_status_is_read_from_history_not_a_contract_status_field():
    contract, history = make_contract()

    contract_field_names = {field.name for field in US08TestContract._meta.fields}

    assert "status" not in contract_field_names
    assert history.status == "pending_payment"
