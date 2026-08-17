from http import HTTPStatus

import pytest

from tests.api.clients.stripe_client import StripeApiClient
from tests.api.constants import (
    CaptureMethod,
    CardBrand,
    NextActionType,
    PaymentIntentStatus,
    RequestThreeDSecure,
    StripeErrorCode,
    StripeErrorType,
    StripeTestPaymentMethod,
)


@pytest.mark.smoke
def test_3d_secure_required_payment_requires_customer_action(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    response = stripe_client.create_payment_intent(
        amount=1500,
        payment_method=StripeTestPaymentMethod.THREE_D_SECURE_REQUIRED,
        confirm=True,
        metadata=test_metadata,
    )

    assert response.status_code == HTTPStatus.OK, response.text
    payment_intent = response.json()
    assert payment_intent['status'] == PaymentIntentStatus.REQUIRES_ACTION
    assert payment_intent['amount'] == 1500
    assert payment_intent['amount_received'] == 0
    assert payment_intent['next_action']['type'] == NextActionType.USE_STRIPE_SDK
    assert payment_intent['metadata'] == test_metadata
    assert payment_intent['livemode'] is False

    payment_method_response = stripe_client.retrieve_payment_method(
        payment_intent['payment_method']
    )
    assert payment_method_response.status_code == HTTPStatus.OK, payment_method_response.text
    card = payment_method_response.json()['card']
    assert card['brand'] == CardBrand.VISA
    assert card['three_d_secure_usage']['supported'] is True

    cancel_response = stripe_client.cancel_payment_intent(payment_intent['id'])
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text
    assert cancel_response.json()['status'] == PaymentIntentStatus.CANCELED


@pytest.mark.regression
def test_3d_secure_payment_state_can_be_retrieved(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    create_response = stripe_client.create_payment_intent(
        amount=1600,
        payment_method=StripeTestPaymentMethod.THREE_D_SECURE_REQUIRED,
        confirm=True,
        metadata=test_metadata,
    )
    assert create_response.status_code == HTTPStatus.OK, create_response.text
    payment_intent_id = create_response.json()['id']

    retrieve_response = stripe_client.retrieve_payment_intent(payment_intent_id)

    assert retrieve_response.status_code == HTTPStatus.OK, retrieve_response.text
    payment_intent = retrieve_response.json()
    assert payment_intent['id'] == payment_intent_id
    assert payment_intent['status'] == PaymentIntentStatus.REQUIRES_ACTION
    assert payment_intent['next_action']['type'] == NextActionType.USE_STRIPE_SDK
    assert payment_intent['amount'] == 1600
    assert payment_intent['metadata'] == test_metadata

    cancel_response = stripe_client.cancel_payment_intent(payment_intent_id)
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text


@pytest.mark.regression
def test_3d_secure_required_action_can_be_returned_as_error(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    response = stripe_client.create_payment_intent(
        amount=1700,
        payment_method=StripeTestPaymentMethod.THREE_D_SECURE_REQUIRED,
        confirm=True,
        error_on_requires_action=True,
        metadata=test_metadata,
    )

    assert response.status_code == HTTPStatus.PAYMENT_REQUIRED, response.text
    error = response.json()['error']
    assert error['type'] == StripeErrorType.CARD_ERROR
    assert error['code'] == StripeErrorCode.AUTHENTICATION_REQUIRED
    assert error['payment_intent']['status'] == PaymentIntentStatus.REQUIRES_PAYMENT_METHOD

    cancel_response = stripe_client.cancel_payment_intent(error['payment_intent']['id'])
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text


@pytest.mark.regression
def test_manual_capture_waits_for_3d_secure_authentication(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    create_response = stripe_client.create_payment_intent(
        amount=1800,
        payment_method=StripeTestPaymentMethod.THREE_D_SECURE_REQUIRED,
        confirm=True,
        capture_method=CaptureMethod.MANUAL,
        metadata=test_metadata,
    )
    assert create_response.status_code == HTTPStatus.OK, create_response.text
    payment_intent = create_response.json()
    assert payment_intent['status'] == PaymentIntentStatus.REQUIRES_ACTION
    assert payment_intent['amount_capturable'] == 0
    assert payment_intent['next_action']['type'] == NextActionType.USE_STRIPE_SDK

    capture_response = stripe_client.capture_payment_intent(payment_intent['id'])

    assert capture_response.status_code == HTTPStatus.BAD_REQUEST, capture_response.text
    error = capture_response.json()['error']
    assert error['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert error['code'] == StripeErrorCode.PAYMENT_INTENT_UNEXPECTED_STATE

    cancel_response = stripe_client.cancel_payment_intent(payment_intent['id'])
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text


@pytest.mark.regression
def test_3d_secure_processing_error_card_requires_customer_action_first(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    response = stripe_client.create_payment_intent(
        amount=1900,
        payment_method=StripeTestPaymentMethod.THREE_D_SECURE_PROCESSING_ERROR,
        confirm=True,
        metadata=test_metadata,
    )

    assert response.status_code == HTTPStatus.OK, response.text
    payment_intent = response.json()
    assert payment_intent['status'] == PaymentIntentStatus.REQUIRES_ACTION
    assert payment_intent['amount_received'] == 0
    assert payment_intent['last_payment_error'] is None
    assert payment_intent['next_action']['type'] == NextActionType.USE_STRIPE_SDK

    cancel_response = stripe_client.cancel_payment_intent(payment_intent['id'])
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text


@pytest.mark.regression
def test_card_without_3d_secure_support_succeeds_without_action(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    response = stripe_client.create_payment_intent(
        amount=2000,
        payment_method=StripeTestPaymentMethod.THREE_D_SECURE_NOT_SUPPORTED,
        confirm=True,
        request_three_d_secure=RequestThreeDSecure.ANY,
        metadata=test_metadata,
    )

    assert response.status_code == HTTPStatus.OK, response.text
    payment_intent = response.json()
    assert payment_intent['status'] == PaymentIntentStatus.SUCCEEDED
    assert payment_intent['amount_received'] == 2000
    assert payment_intent['next_action'] is None
    assert payment_intent['payment_method_options']['card']['request_three_d_secure'] == (
        RequestThreeDSecure.ANY
    )
    assert payment_intent['metadata'] == test_metadata
