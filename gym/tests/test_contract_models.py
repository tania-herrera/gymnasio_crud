"""Model structure and integrity requirements for US-07."""

from django.apps import apps
from django.db import models


def test_contract_matches_data_contract():
    contract = apps.get_model("api", "Contract")

    assert contract._meta.db_table == "contract"

    assert {field.name for field in contract._meta.local_fields} == {
        "id",
        "member",
        "instalment_plan",
        "venue",
        "start_date",
        "end_date",
    }


def test_contract_required_relationships():
    contract = apps.get_model("api", "Contract")

    for name, target in (
        ("member", "Member"),
        ("instalment_plan", "InstalmentPlan"),
        ("venue", "Venue"),
    ):
        field = contract._meta.get_field(name)

        assert isinstance(field, models.ForeignKey)
        assert field.related_model is apps.get_model("api", target)
        assert not field.null
        assert field.remote_field.on_delete is models.PROTECT


def test_contract_dates_are_required_datetimes():
    contract = apps.get_model("api", "Contract")

    for name in ("start_date", "end_date"):
        field = contract._meta.get_field(name)
        assert isinstance(field, models.DateTimeField)
        assert not field.null


def test_history_matches_data_contract():
    history = apps.get_model("api", "ContractStatusHistory")

    assert history._meta.db_table == "contract_status_history"

    assert {field.name for field in history._meta.local_fields} == {
        "id",
        "contract",
        "status",
        "changed_at",
        "observation",
    }


def test_history_status_choices():
    history = apps.get_model("api", "ContractStatusHistory")
    field = history._meta.get_field("status")

    assert {value for value, _ in field.choices} == {
        "pending_payment",
        "pending_start",
        "active",
        "expired",
        "cancelled",
    }


def test_payment_is_registered_and_unique_per_contract():
    payment = apps.get_model("api", "Payment")
    contract = apps.get_model("api", "Contract")

    field = payment._meta.get_field("contract")

    assert field.related_model is contract
    assert field.unique
    assert field.remote_field.related_name == "payment"
    assert not field.null
