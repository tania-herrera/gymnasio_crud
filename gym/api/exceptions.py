"""Custom Exceptions raised by the Rest Api service."""


class ContractCancellationError(Exception):
    """Base exception for contract cancellation domain errors."""


class ContractNotFoundError(ContractCancellationError):
    """Raised when the target contract does not exist."""


class CancellationConflictError(ContractCancellationError):
    """Raised when a retry conflicts with an already recorded cancellation."""


class CancellationNotAllowedError(ContractCancellationError):
    """Raised when the contract state or validity period forbids cancellation."""


class ContractStateInconsistencyError(ContractCancellationError):
    """Raised when persisted contract data cannot represent a valid state."""

    def __init__(self, reason_code: str, message: str = "Inconsistent contract state"):
        super().__init__(message)
        self.reason_code = reason_code


class InvalidCancellationDataError(ContractCancellationError):
    """Raised when cancellation input does not satisfy CT-05."""


class DuplicateCancellationError(Exception):
    """Repository signal that a concurrent transaction already cancelled the contract."""


class DuplicatePaymentError(Exception):
    """Repository signal that a payment already exists for the contract.

    The service re-reads that payment and decides whether the retry is
    equivalent or conflicts with the previously confirmed result.
    """


class PaymentRegistrationError(Exception):
    """Base exception for payment registration errors."""


class InvalidPaymentDataError(PaymentRegistrationError):
    """Raised when payment data does not satisfy CT-04."""


class PaymentConflictError(PaymentRegistrationError):
    """Raised when a contract already has a different payment result."""


class PaymentNotAllowedError(PaymentRegistrationError):
    """Raised when the contract is not in the formalization payment step."""
