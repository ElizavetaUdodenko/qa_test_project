from http import HTTPStatus
from uuid import uuid4

import pytest

from tests.api.clients.stripe_client import StripeApiClient
from tests.api.constants import (
    CaptureMethod,
    PaymentIntentStatus,
    StripeErrorCode,
    StripeErrorParam,
    StripeErrorType,
    StripeTestPaymentMethod,
)


@pytest.mark.smoke
def test_manual_payment_can_be_fully_captured(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    authorize_response = stripe_client.create_payment_intent(
        amount=1500,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        capture_method=CaptureMethod.MANUAL,
        metadata=test_metadata,
    )

    assert authorize_response.status_code == HTTPStatus.OK, authorize_response.text
    authorized_intent = authorize_response.json()
    assert authorized_intent['status'] == PaymentIntentStatus.REQUIRES_CAPTURE
    assert authorized_intent['capture_method'] == CaptureMethod.MANUAL
    assert authorized_intent['amount_capturable'] == 1500
    assert authorized_intent['amount_received'] == 0

    capture_response = stripe_client.capture_payment_intent(authorized_intent['id'])

    assert capture_response.status_code == HTTPStatus.OK, capture_response.text
    captured_intent = capture_response.json()
    assert captured_intent['status'] == PaymentIntentStatus.SUCCEEDED
    assert captured_intent['amount_capturable'] == 0
    assert captured_intent['amount_received'] == 1500


@pytest.mark.regression
def test_manual_payment_can_be_partially_captured(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    authorize_response = stripe_client.create_payment_intent(
        amount=2000,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        capture_method=CaptureMethod.MANUAL,
        metadata=test_metadata,
    )
    assert authorize_response.status_code == HTTPStatus.OK, authorize_response.text
    authorized_intent = authorize_response.json()
    assert authorized_intent['status'] == PaymentIntentStatus.REQUIRES_CAPTURE
    assert authorized_intent['amount_capturable'] == 2000

    capture_response = stripe_client.capture_payment_intent(
        authorized_intent['id'],
        amount_to_capture=1200,
    )

    assert capture_response.status_code == HTTPStatus.OK, capture_response.text
    captured_intent = capture_response.json()
    assert captured_intent['status'] == PaymentIntentStatus.SUCCEEDED
    assert captured_intent['amount'] == 2000
    assert captured_intent['amount_received'] == 1200
    assert captured_intent['amount_capturable'] == 0


@pytest.mark.regression
def test_capture_rejects_amount_above_authorized_amount(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    authorize_response = stripe_client.create_payment_intent(
        amount=1000,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        capture_method=CaptureMethod.MANUAL,
        metadata=test_metadata,
    )
    assert authorize_response.status_code == HTTPStatus.OK, authorize_response.text
    authorized_intent = authorize_response.json()
    assert authorized_intent['status'] == PaymentIntentStatus.REQUIRES_CAPTURE

    capture_response = stripe_client.capture_payment_intent(
        authorized_intent['id'],
        amount_to_capture=1100,
    )

    assert capture_response.status_code == HTTPStatus.BAD_REQUEST, capture_response.text
    error = capture_response.json()['error']
    assert error['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert error['code'] == StripeErrorCode.AMOUNT_TOO_LARGE

    cancel_response = stripe_client.cancel_payment_intent(authorized_intent['id'])
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text


@pytest.mark.regression
def test_uncaptured_payment_can_be_cancelled(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    authorize_response = stripe_client.create_payment_intent(
        amount=1500,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        capture_method=CaptureMethod.MANUAL,
        metadata=test_metadata,
    )
    assert authorize_response.status_code == HTTPStatus.OK, authorize_response.text
    authorized_intent = authorize_response.json()
    assert authorized_intent['status'] == PaymentIntentStatus.REQUIRES_CAPTURE
    assert authorized_intent['amount_capturable'] == 1500

    cancel_response = stripe_client.cancel_payment_intent(authorized_intent['id'])

    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text
    canceled_intent = cancel_response.json()
    assert canceled_intent['status'] == PaymentIntentStatus.CANCELED
    assert canceled_intent['amount_capturable'] == 0
    assert canceled_intent['amount_received'] == 0


@pytest.mark.regression
def test_captured_payment_cannot_be_captured_again(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    authorize_response = stripe_client.create_payment_intent(
        amount=1500,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        capture_method=CaptureMethod.MANUAL,
        metadata=test_metadata,
    )
    assert authorize_response.status_code == HTTPStatus.OK, authorize_response.text
    authorized_intent = authorize_response.json()
    assert authorized_intent['status'] == PaymentIntentStatus.REQUIRES_CAPTURE

    first_capture_response = stripe_client.capture_payment_intent(authorized_intent['id'])
    assert first_capture_response.status_code == HTTPStatus.OK, first_capture_response.text
    assert first_capture_response.json()['status'] == PaymentIntentStatus.SUCCEEDED

    second_capture_response = stripe_client.capture_payment_intent(authorized_intent['id'])

    assert second_capture_response.status_code == HTTPStatus.BAD_REQUEST, (
        second_capture_response.text
    )
    second_capture_error = second_capture_response.json()['error']
    assert second_capture_error['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert second_capture_error['code'] == StripeErrorCode.PAYMENT_INTENT_UNEXPECTED_STATE


@pytest.mark.regression
@pytest.mark.parametrize(
    ('amount_to_capture', 'expected_error_param'),
    [
        pytest.param(0, StripeErrorParam.AMOUNT, id='zero'),
        pytest.param(-1, StripeErrorParam.AMOUNT_TO_CAPTURE, id='negative'),
    ],
)
def test_non_positive_capture_amount_is_rejected(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
    amount_to_capture: int,
    expected_error_param: StripeErrorParam,
) -> None:
    authorize_response = stripe_client.create_payment_intent(
        amount=1000,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        capture_method=CaptureMethod.MANUAL,
        metadata=test_metadata,
    )
    assert authorize_response.status_code == HTTPStatus.OK, authorize_response.text
    authorized_intent = authorize_response.json()
    assert authorized_intent['status'] == PaymentIntentStatus.REQUIRES_CAPTURE

    capture_response = stripe_client.capture_payment_intent(
        authorized_intent['id'],
        amount_to_capture=amount_to_capture,
    )

    assert capture_response.status_code == HTTPStatus.BAD_REQUEST, capture_response.text
    capture_error = capture_response.json()['error']
    assert capture_error['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert capture_error['param'] == expected_error_param

    cancel_response = stripe_client.cancel_payment_intent(authorized_intent['id'])
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text


@pytest.mark.regression
def test_cancelled_payment_cannot_be_captured(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    create_response = stripe_client.create_payment_intent(
        amount=1000,
        metadata=test_metadata,
    )
    assert create_response.status_code == HTTPStatus.OK, create_response.text
    payment_intent_id = create_response.json()['id']

    cancel_response = stripe_client.cancel_payment_intent(payment_intent_id)
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text
    assert cancel_response.json()['status'] == PaymentIntentStatus.CANCELED

    capture_response = stripe_client.capture_payment_intent(payment_intent_id)

    assert capture_response.status_code == HTTPStatus.BAD_REQUEST, capture_response.text
    capture_error = capture_response.json()['error']
    assert capture_error['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert capture_error['code'] == StripeErrorCode.PAYMENT_INTENT_UNEXPECTED_STATE


@pytest.mark.regression
def test_payment_requiring_payment_method_cannot_be_captured(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    create_response = stripe_client.create_payment_intent(
        amount=1000,
        metadata=test_metadata,
    )
    assert create_response.status_code == HTTPStatus.OK, create_response.text
    payment_intent = create_response.json()
    assert payment_intent['status'] == PaymentIntentStatus.REQUIRES_PAYMENT_METHOD

    capture_response = stripe_client.capture_payment_intent(payment_intent['id'])

    assert capture_response.status_code == HTTPStatus.BAD_REQUEST, capture_response.text
    capture_error = capture_response.json()['error']
    assert capture_error['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert capture_error['code'] == StripeErrorCode.PAYMENT_INTENT_UNEXPECTED_STATE

    cancel_response = stripe_client.cancel_payment_intent(payment_intent['id'])
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text


@pytest.mark.regression
def test_manual_payment_can_be_captured_with_idempotency_key(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    authorize_response = stripe_client.create_payment_intent(
        amount=1500,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        capture_method=CaptureMethod.MANUAL,
        metadata=test_metadata,
    )
    assert authorize_response.status_code == HTTPStatus.OK, authorize_response.text
    authorized_intent = authorize_response.json()
    assert authorized_intent['status'] == PaymentIntentStatus.REQUIRES_CAPTURE

    capture_response = stripe_client.capture_payment_intent(
        authorized_intent['id'],
        idempotency_key=str(uuid4()),
    )

    assert capture_response.status_code == HTTPStatus.OK, capture_response.text
    captured_intent = capture_response.json()
    assert captured_intent['id'] == authorized_intent['id']
    assert captured_intent['status'] == PaymentIntentStatus.SUCCEEDED
    assert captured_intent['amount_received'] == 1500


@pytest.mark.regression
def test_idempotency_key_replays_manual_capture_result(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    authorize_response = stripe_client.create_payment_intent(
        amount=1500,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        capture_method=CaptureMethod.MANUAL,
        metadata=test_metadata,
    )
    assert authorize_response.status_code == HTTPStatus.OK, authorize_response.text
    authorized_intent = authorize_response.json()
    assert authorized_intent['status'] == PaymentIntentStatus.REQUIRES_CAPTURE
    idempotency_key = str(uuid4())

    first_capture_response = stripe_client.capture_payment_intent(
        authorized_intent['id'],
        idempotency_key=idempotency_key,
    )
    second_capture_response = stripe_client.capture_payment_intent(
        authorized_intent['id'],
        idempotency_key=idempotency_key,
    )

    assert first_capture_response.status_code == HTTPStatus.OK, first_capture_response.text
    assert second_capture_response.status_code == HTTPStatus.OK, second_capture_response.text

    first_capture_data = first_capture_response.json()
    second_capture_data = second_capture_response.json()
    assert first_capture_data['id'] == second_capture_data['id']
    assert first_capture_data['status'] == PaymentIntentStatus.SUCCEEDED
    assert second_capture_data['status'] == PaymentIntentStatus.SUCCEEDED
    assert first_capture_data['amount_received'] == 1500
    assert second_capture_data['amount_received'] == 1500
