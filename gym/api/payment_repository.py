"""Django ORM adapter for the US-08 payment store contract.

The Payment model is injected so this adapter can be developed before the
Contract model is integrated into the shared app. The final model must expose
`contract` as a unique ForeignKey, as specified by ER v0.6 / CT-04.
"""

from .payment_service import DuplicatePaymentError


class DjangoPaymentStore:
    """Persist payments through a Django model with unique `contract_id`."""

    def __init__(self, payment_model):
        self.payment_model = payment_model

    def get_by_contract_id(self, contract_id: int):
        return self.payment_model.objects.filter(contract_id=contract_id).first()

    def create(self, *, contract, amount, payment_date):
        payment, created = self.payment_model.objects.get_or_create(
            contract_id=contract.pk,
            defaults={
                "contract": contract,
                "amount": amount,
                "payment_date": payment_date,
            },
        )
        if not created:
            raise DuplicatePaymentError(
                "A payment already exists for this contract."
            )
        return payment
