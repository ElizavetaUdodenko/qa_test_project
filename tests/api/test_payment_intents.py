from http import HTTPStatus
from uuid import uuid4

import pytest

from tests.api.clients.stripe_client import StripeApiClient
from tests.api.constants import (
    DEFAULT_CURRENCY,
    MALFORMED_PAYMENT_INTENT_ID,
    MAX_IDEMPOTENCY_KEY_LENGTH,
    NONEXISTENT_PAYMENT_INTENT_ID,
    NONEXISTENT_REFUND_ID,
    CardBrand,
    PaymentIntentStatus,
    PaymentMethodType,
    StripeErrorCode,
    StripeErrorType,
    StripeObjectType,
    StripeTestPaymentMethod,
)


@pytest.mark.smoke
@pytest.mark.parametrize(
    ('payment_method', 'expected_brand'),
    [
        pytest.param(StripeTestPaymentMethod.VISA, CardBrand.VISA, id='visa'),
        pytest.param(
            StripeTestPaymentMethod.MASTERCARD,
            CardBrand.MASTERCARD,
            id='mastercard',
        ),
        pytest.param(StripeTestPaymentMethod.AMEX, CardBrand.AMEX, id='american-express'),
        pytest.param(StripeTestPaymentMethod.DISCOVER, CardBrand.DISCOVER, id='discover'),
    ],
)
def test_successful_card_payment(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
    payment_method: StripeTestPaymentMethod,
    expected_brand: CardBrand,
) -> None:
    response = stripe_client.create_payment_intent(
        amount=1500,
        payment_method=payment_method,
        confirm=True,
        metadata=test_metadata,
    )

    assert response.status_code == HTTPStatus.OK, response.text
    payment_intent_data = response.json()
    assert payment_intent_data['object'] == StripeObjectType.PAYMENT_INTENT
    assert payment_intent_data['amount'] == 1500
    assert payment_intent_data['amount_received'] == 1500
    assert payment_intent_data['currency'] == DEFAULT_CURRENCY
    assert payment_intent_data['payment_method_types'] == [PaymentMethodType.CARD]
    assert payment_intent_data['status'] == PaymentIntentStatus.SUCCEEDED
    assert payment_intent_data['metadata'] == test_metadata
    assert isinstance(payment_intent_data['latest_charge'], str)
    assert payment_intent_data['latest_charge']
    assert payment_intent_data['livemode'] is False

    payment_method_response = stripe_client.retrieve_payment_method(
        payment_intent_data['payment_method']
    )
    assert payment_method_response.status_code == HTTPStatus.OK, payment_method_response.text
    assert payment_method_response.json()['card']['brand'] == expected_brand


@pytest.mark.regression
def test_payment_intent_can_be_retrieved(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    create_response = stripe_client.create_payment_intent(
        amount=1200,
        metadata=test_metadata,
    )
    assert create_response.status_code == HTTPStatus.OK, create_response.text
    payment_intent_id = create_response.json()['id']

    retrieve_response = stripe_client.retrieve_payment_intent(payment_intent_id)

    assert retrieve_response.status_code == HTTPStatus.OK, retrieve_response.text
    assert retrieve_response.json()['id'] == payment_intent_id
    assert retrieve_response.json()['status'] == PaymentIntentStatus.REQUIRES_PAYMENT_METHOD

    cancel_response = stripe_client.cancel_payment_intent(payment_intent_id)
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text


@pytest.mark.regression
def test_idempotency_key_prevents_duplicate_payment_intents(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    idempotency_key = str(uuid4())

    first_response = stripe_client.create_payment_intent(
        amount=1800,
        idempotency_key=idempotency_key,
        metadata=test_metadata,
    )
    second_response = stripe_client.create_payment_intent(
        amount=1800,
        idempotency_key=idempotency_key,
        metadata=test_metadata,
    )

    assert first_response.status_code == HTTPStatus.OK, first_response.text
    assert second_response.status_code == HTTPStatus.OK, second_response.text
    assert first_response.json()['id'] == second_response.json()['id']

    cancel_response = stripe_client.cancel_payment_intent(first_response.json()['id'])
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text


@pytest.mark.regression
def test_idempotency_key_rejects_changed_amount(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    idempotency_key = str(uuid4())

    first_response = stripe_client.create_payment_intent(
        amount=1000,
        idempotency_key=idempotency_key,
        metadata=test_metadata,
    )
    assert first_response.status_code == HTTPStatus.OK, first_response.text

    second_response = stripe_client.create_payment_intent(
        amount=2000,
        idempotency_key=idempotency_key,
        metadata=test_metadata,
    )

    assert second_response.status_code == HTTPStatus.BAD_REQUEST, second_response.text
    assert second_response.json()['error']['type'] == StripeErrorType.IDEMPOTENCY_ERROR

    cancel_response = stripe_client.cancel_payment_intent(first_response.json()['id'])
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text


@pytest.mark.regression
def test_idempotency_key_can_be_reused_after_validation_error(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    idempotency_key = str(uuid4())

    invalid_response = stripe_client.create_payment_intent(
        amount=-1,
        idempotency_key=idempotency_key,
        metadata=test_metadata,
    )
    assert invalid_response.status_code == HTTPStatus.BAD_REQUEST, invalid_response.text
    assert invalid_response.json()['error']['type'] == StripeErrorType.INVALID_REQUEST_ERROR

    valid_response = stripe_client.create_payment_intent(
        amount=1000,
        idempotency_key=idempotency_key,
        metadata=test_metadata,
    )

    assert valid_response.status_code == HTTPStatus.OK, valid_response.text
    assert valid_response.json()['amount'] == 1000

    cancel_response = stripe_client.cancel_payment_intent(valid_response.json()['id'])
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text


@pytest.mark.regression
def test_different_idempotency_keys_create_different_payment_intents(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    first_response = stripe_client.create_payment_intent(
        amount=1000,
        idempotency_key=str(uuid4()),
        metadata=test_metadata,
    )
    second_response = stripe_client.create_payment_intent(
        amount=1000,
        idempotency_key=str(uuid4()),
        metadata=test_metadata,
    )

    assert first_response.status_code == HTTPStatus.OK, first_response.text
    assert second_response.status_code == HTTPStatus.OK, second_response.text
    assert first_response.json()['id'] != second_response.json()['id']

    for response in (first_response, second_response):
        cancel_response = stripe_client.cancel_payment_intent(response.json()['id'])
        assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text


@pytest.mark.regression
def test_payment_intent_can_be_cancelled(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    create_response = stripe_client.create_payment_intent(
        amount=900,
        metadata=test_metadata,
    )
    assert create_response.status_code == HTTPStatus.OK, create_response.text

    cancel_response = stripe_client.cancel_payment_intent(create_response.json()['id'])

    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text
    assert cancel_response.json()['status'] == PaymentIntentStatus.CANCELED


@pytest.mark.regression
def test_cancelled_payment_intent_cannot_be_cancelled_again(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    create_response = stripe_client.create_payment_intent(
        amount=900,
        metadata=test_metadata,
    )
    assert create_response.status_code == HTTPStatus.OK, create_response.text
    payment_intent_id = create_response.json()['id']

    first_cancel_response = stripe_client.cancel_payment_intent(payment_intent_id)
    assert first_cancel_response.status_code == HTTPStatus.OK, first_cancel_response.text
    assert first_cancel_response.json()['status'] == PaymentIntentStatus.CANCELED

    second_cancel_response = stripe_client.cancel_payment_intent(payment_intent_id)

    assert second_cancel_response.status_code == HTTPStatus.BAD_REQUEST, second_cancel_response.text
    assert second_cancel_response.json()['error']['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert (
        second_cancel_response.json()['error']['code']
        == StripeErrorCode.PAYMENT_INTENT_UNEXPECTED_STATE
    )


@pytest.mark.regression
def test_succeeded_payment_intent_cannot_be_cancelled(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    create_response = stripe_client.create_payment_intent(
        amount=900,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert create_response.status_code == HTTPStatus.OK, create_response.text
    assert create_response.json()['status'] == PaymentIntentStatus.SUCCEEDED

    cancel_response = stripe_client.cancel_payment_intent(create_response.json()['id'])

    assert cancel_response.status_code == HTTPStatus.BAD_REQUEST, cancel_response.text
    assert cancel_response.json()['error']['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert (
        cancel_response.json()['error']['code'] == StripeErrorCode.PAYMENT_INTENT_UNEXPECTED_STATE
    )


@pytest.mark.regression
def test_automatically_captured_payment_cannot_be_captured_again(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    create_response = stripe_client.create_payment_intent(
        amount=900,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert create_response.status_code == HTTPStatus.OK, create_response.text
    assert create_response.json()['status'] == PaymentIntentStatus.SUCCEEDED

    capture_response = stripe_client.capture_payment_intent(create_response.json()['id'])

    assert capture_response.status_code == HTTPStatus.BAD_REQUEST, capture_response.text
    assert capture_response.json()['error']['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert (
        capture_response.json()['error']['code'] == StripeErrorCode.PAYMENT_INTENT_UNEXPECTED_STATE
    )


@pytest.mark.regression
@pytest.mark.parametrize(
    ('client_method', 'resource_id'),
    [
        pytest.param(
            'retrieve_payment_intent',
            MALFORMED_PAYMENT_INTENT_ID,
            id='malformed-payment-intent-id',
        ),
        pytest.param(
            'retrieve_payment_intent',
            NONEXISTENT_PAYMENT_INTENT_ID,
            id='nonexistent-payment-intent',
        ),
        pytest.param('retrieve_refund', NONEXISTENT_REFUND_ID, id='nonexistent-refund'),
    ],
)
def test_invalid_or_missing_resource_returns_not_found(
    stripe_client: StripeApiClient,
    client_method: str,
    resource_id: str,
) -> None:
    response = getattr(stripe_client, client_method)(resource_id)

    assert response.status_code == HTTPStatus.NOT_FOUND, response.text
    assert response.json()['error']['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert response.json()['error']['code'] == StripeErrorCode.RESOURCE_MISSING


@pytest.mark.regression
def test_idempotency_key_longer_than_limit_is_rejected(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    response = stripe_client.create_payment_intent(
        amount=1000,
        idempotency_key='x' * (MAX_IDEMPOTENCY_KEY_LENGTH + 1),
        metadata=test_metadata,
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST, response.text
    assert response.json()['error']['type'] == StripeErrorType.IDEMPOTENCY_ERROR


@pytest.mark.regression
def test_idempotency_key_cannot_be_reused_for_different_endpoint(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    idempotency_key = str(uuid4())
    payment_response = stripe_client.create_payment_intent(
        amount=1000,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        idempotency_key=idempotency_key,
        metadata=test_metadata,
    )
    assert payment_response.status_code == HTTPStatus.OK, payment_response.text

    refund_response = stripe_client.create_refund(
        payment_response.json()['id'],
        amount=400,
        idempotency_key=idempotency_key,
    )

    assert refund_response.status_code == HTTPStatus.BAD_REQUEST, refund_response.text
    assert refund_response.json()['error']['type'] == StripeErrorType.IDEMPOTENCY_ERROR


@pytest.mark.regression
def test_idempotency_key_replays_card_decline_error(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    idempotency_key = str(uuid4())

    first_response = stripe_client.create_payment_intent(
        amount=1500,
        payment_method=StripeTestPaymentMethod.GENERIC_DECLINE,
        confirm=True,
        idempotency_key=idempotency_key,
        metadata=test_metadata,
    )
    second_response = stripe_client.create_payment_intent(
        amount=1500,
        payment_method=StripeTestPaymentMethod.GENERIC_DECLINE,
        confirm=True,
        idempotency_key=idempotency_key,
        metadata=test_metadata,
    )
    assert first_response.status_code == HTTPStatus.PAYMENT_REQUIRED, first_response.text
    assert second_response.status_code == HTTPStatus.PAYMENT_REQUIRED, second_response.text
    assert first_response.json() == second_response.json()
    error = first_response.json()['error']
    assert error['type'] == StripeErrorType.CARD_ERROR
    assert error['code'] == StripeErrorCode.CARD_DECLINED


@pytest.mark.regression
def test_idempotency_key_rejects_changed_metadata(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    idempotency_key = str(uuid4())
    first_metadata = {**test_metadata, 'attempt': 'first'}
    second_metadata = {**test_metadata, 'attempt': 'second'}

    first_response = stripe_client.create_payment_intent(
        amount=1000,
        idempotency_key=idempotency_key,
        metadata=first_metadata,
    )
    assert first_response.status_code == HTTPStatus.OK, first_response.text

    second_response = stripe_client.create_payment_intent(
        amount=1000,
        idempotency_key=idempotency_key,
        metadata=second_metadata,
    )

    assert second_response.status_code == HTTPStatus.BAD_REQUEST, second_response.text
    assert second_response.json()['error']['type'] == StripeErrorType.IDEMPOTENCY_ERROR

    cancel_response = stripe_client.cancel_payment_intent(first_response.json()['id'])
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text
