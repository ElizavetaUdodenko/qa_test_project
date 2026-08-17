from http import HTTPStatus

import pytest

from tests.api.clients.stripe_client import StripeApiClient
from tests.api.constants import (
    TEST_BANK_ACCOUNT_HOLDER_NAME,
    TEST_US_BANK_ACCOUNT_NUMBER,
    TEST_US_BANK_ROUTING_NUMBER,
    USD_CURRENCY,
    DeclineCode,
    PaymentMethodType,
    StripeErrorCode,
    StripeErrorParam,
    StripeErrorType,
    StripeObjectType,
    StripeTestPaymentMethod,
)


@pytest.mark.regression
@pytest.mark.parametrize(
    ('payment_method', 'expected_code', 'expected_decline_code'),
    [
        (
            StripeTestPaymentMethod.GENERIC_DECLINE,
            StripeErrorCode.CARD_DECLINED,
            DeclineCode.GENERIC_DECLINE,
        ),
        (
            StripeTestPaymentMethod.INSUFFICIENT_FUNDS,
            StripeErrorCode.CARD_DECLINED,
            DeclineCode.INSUFFICIENT_FUNDS,
        ),
    ],
)
def test_card_decline_is_reported(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
    payment_method: StripeTestPaymentMethod,
    expected_code: StripeErrorCode,
    expected_decline_code: DeclineCode,
) -> None:
    response = stripe_client.create_payment_intent(
        amount=1500,
        payment_method=payment_method,
        confirm=True,
        metadata=test_metadata,
    )

    assert response.status_code == HTTPStatus.PAYMENT_REQUIRED, response.text
    error = response.json()['error']
    assert error['type'] == StripeErrorType.CARD_ERROR
    assert error['code'] == expected_code
    assert error['decline_code'] == expected_decline_code


@pytest.mark.regression
@pytest.mark.parametrize('amount', [pytest.param(0, id='zero'), pytest.param(-1, id='negative')])
def test_non_positive_amount_is_rejected(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
    amount: int,
) -> None:
    response = stripe_client.create_payment_intent(
        amount=amount,
        metadata=test_metadata,
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST, response.text
    error = response.json()['error']
    assert error['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert error['param'] == StripeErrorParam.AMOUNT


@pytest.mark.regression
def test_unsupported_currency_is_rejected(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    response = stripe_client.create_payment_intent(
        amount=1000,
        currency='invalid',
        metadata=test_metadata,
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST, response.text
    error = response.json()['error']
    assert error['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert error['param'] == StripeErrorParam.CURRENCY


@pytest.mark.regression
def test_confirm_without_payment_method_is_rejected(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    response = stripe_client.create_payment_intent(
        amount=1000,
        confirm=True,
        metadata=test_metadata,
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST, response.text
    error = response.json()['error']
    assert error['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert error['code'] == StripeErrorCode.PAYMENT_INTENT_UNEXPECTED_STATE


@pytest.mark.regression
def test_non_card_payment_method_is_rejected_for_card_payment_intent(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    payment_method_response = stripe_client.create_us_bank_account_payment_method(
        routing_number=TEST_US_BANK_ROUTING_NUMBER,
        account_number=TEST_US_BANK_ACCOUNT_NUMBER,
        account_holder_name=TEST_BANK_ACCOUNT_HOLDER_NAME,
        metadata=test_metadata,
    )
    assert payment_method_response.status_code == HTTPStatus.OK, payment_method_response.text

    non_card_payment_method_data = payment_method_response.json()
    assert non_card_payment_method_data['object'] == StripeObjectType.PAYMENT_METHOD
    assert non_card_payment_method_data['type'] == PaymentMethodType.US_BANK_ACCOUNT

    response = stripe_client.create_payment_intent(
        amount=1000,
        currency=USD_CURRENCY,
        payment_method=non_card_payment_method_data['id'],
        confirm=True,
        metadata=test_metadata,
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST, response.text
    error = response.json()['error']
    assert error['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert PaymentMethodType.US_BANK_ACCOUNT in error['message']
    assert PaymentMethodType.CARD in error['message']
