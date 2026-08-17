from enum import StrEnum

DEFAULT_CURRENCY = 'eur'
MALFORMED_PAYMENT_INTENT_ID = 'invalid-id'
MAX_IDEMPOTENCY_KEY_LENGTH = 255
NONEXISTENT_PAYMENT_INTENT_ID = 'pi_nonexistent'
NONEXISTENT_REFUND_ID = 're_nonexistent'
TEST_SUITE_NAME = 'qa_test_project'
TEST_BANK_ACCOUNT_HOLDER_NAME = 'Test Account Holder'
TEST_US_BANK_ACCOUNT_NUMBER = '000123456789'
TEST_US_BANK_ROUTING_NUMBER = '110000000'
USD_CURRENCY = 'usd'


class PaymentIntentStatus(StrEnum):
    CANCELED = 'canceled'
    REQUIRES_ACTION = 'requires_action'
    REQUIRES_CAPTURE = 'requires_capture'
    REQUIRES_PAYMENT_METHOD = 'requires_payment_method'
    SUCCEEDED = 'succeeded'


class RefundStatus(StrEnum):
    SUCCEEDED = 'succeeded'


class StripeErrorType(StrEnum):
    CARD_ERROR = 'card_error'
    IDEMPOTENCY_ERROR = 'idempotency_error'
    INVALID_REQUEST_ERROR = 'invalid_request_error'


class StripeErrorCode(StrEnum):
    AMOUNT_TOO_LARGE = 'amount_too_large'
    AUTHENTICATION_REQUIRED = 'authentication_required'
    CARD_DECLINED = 'card_declined'
    PAYMENT_INTENT_UNEXPECTED_STATE = 'payment_intent_unexpected_state'
    RESOURCE_MISSING = 'resource_missing'


class StripeErrorParam(StrEnum):
    AMOUNT = 'amount'
    AMOUNT_TO_CAPTURE = 'amount_to_capture'
    CURRENCY = 'currency'
    STARTING_AFTER = 'starting_after'


class DeclineCode(StrEnum):
    GENERIC_DECLINE = 'generic_decline'
    INSUFFICIENT_FUNDS = 'insufficient_funds'


class CaptureMethod(StrEnum):
    MANUAL = 'manual'


class BankAccountHolderType(StrEnum):
    INDIVIDUAL = 'individual'


class BankAccountType(StrEnum):
    CHECKING = 'checking'


class CardBrand(StrEnum):
    AMEX = 'amex'
    DISCOVER = 'discover'
    MASTERCARD = 'mastercard'
    VISA = 'visa'


class StripeTestPaymentMethod(StrEnum):
    AMEX = 'pm_card_amex'
    DISCOVER = 'pm_card_discover'
    GENERIC_DECLINE = 'pm_card_visa_chargeDeclined'
    INSUFFICIENT_FUNDS = 'pm_card_visa_chargeDeclinedInsufficientFunds'
    MASTERCARD = 'pm_card_mastercard'
    THREE_D_SECURE_NOT_SUPPORTED = 'pm_card_amex_threeDSecureNotSupported'
    THREE_D_SECURE_PROCESSING_ERROR = 'pm_card_threeDSecureRequiredProcessingError'
    THREE_D_SECURE_REQUIRED = 'pm_card_threeDSecure2Required'
    VISA = 'pm_card_visa'


class StripeObjectType(StrEnum):
    LIST = 'list'
    PAYMENT_INTENT = 'payment_intent'
    PAYMENT_METHOD = 'payment_method'
    REFUND = 'refund'


class PaymentMethodType(StrEnum):
    CARD = 'card'
    US_BANK_ACCOUNT = 'us_bank_account'


class NextActionType(StrEnum):
    USE_STRIPE_SDK = 'use_stripe_sdk'


class RequestThreeDSecure(StrEnum):
    ANY = 'any'
    AUTOMATIC = 'automatic'
