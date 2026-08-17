from http import HTTPStatus
from uuid import uuid4

import pytest

from tests.api.clients.stripe_client import StripeApiClient
from tests.api.constants import (
    DEFAULT_CURRENCY,
    NONEXISTENT_REFUND_ID,
    PaymentIntentStatus,
    RefundStatus,
    StripeErrorCode,
    StripeErrorParam,
    StripeErrorType,
    StripeObjectType,
    StripeTestPaymentMethod,
)


@pytest.mark.regression
def test_successful_payment_can_be_refunded(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    payment_response = stripe_client.create_payment_intent(
        amount=1100,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert payment_response.status_code == HTTPStatus.OK, payment_response.text

    refund_response = stripe_client.create_refund(payment_response.json()['id'])

    assert refund_response.status_code == HTTPStatus.OK, refund_response.text
    refund = refund_response.json()
    assert refund['object'] == StripeObjectType.REFUND
    assert refund['amount'] == 1100
    assert refund['currency'] == DEFAULT_CURRENCY
    assert refund['status'] == RefundStatus.SUCCEEDED


@pytest.mark.regression
def test_partial_refund_can_be_retrieved(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    payment_response = stripe_client.create_payment_intent(
        amount=1400,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert payment_response.status_code == HTTPStatus.OK, payment_response.text

    refund_response = stripe_client.create_refund(
        payment_response.json()['id'],
        amount=500,
    )
    assert refund_response.status_code == HTTPStatus.OK, refund_response.text
    refund = refund_response.json()
    assert refund['amount'] == 500
    assert refund['status'] == RefundStatus.SUCCEEDED

    retrieve_response = stripe_client.retrieve_refund(refund['id'])

    assert retrieve_response.status_code == HTTPStatus.OK, retrieve_response.text
    retrieved_refund = retrieve_response.json()
    assert retrieved_refund['id'] == refund['id']
    assert retrieved_refund['payment_intent'] == payment_response.json()['id']
    assert retrieved_refund['amount'] == 500


@pytest.mark.regression
def test_refund_rejects_amount_above_payment_amount(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    payment_response = stripe_client.create_payment_intent(
        amount=1000,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert payment_response.status_code == HTTPStatus.OK, payment_response.text

    payment_intent_id = payment_response.json()['id']
    refund_response = stripe_client.create_refund(payment_intent_id, amount=1100)

    assert refund_response.status_code == HTTPStatus.BAD_REQUEST, refund_response.text
    error = refund_response.json()['error']
    assert error['type'] == StripeErrorType.INVALID_REQUEST_ERROR

    list_response = stripe_client.list_refunds(payment_intent_id=payment_intent_id)
    assert list_response.status_code == HTTPStatus.OK, list_response.text
    assert list_response.json()['data'] == []


@pytest.mark.regression
def test_refunds_can_be_filtered_and_paginated(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    payment_response = stripe_client.create_payment_intent(
        amount=1500,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert payment_response.status_code == HTTPStatus.OK, payment_response.text
    payment_intent_id = payment_response.json()['id']

    first_refund_response = stripe_client.create_refund(payment_intent_id, amount=400)
    second_refund_response = stripe_client.create_refund(payment_intent_id, amount=600)
    assert first_refund_response.status_code == HTTPStatus.OK, first_refund_response.text
    assert second_refund_response.status_code == HTTPStatus.OK, second_refund_response.text
    first_refund_id = first_refund_response.json()['id']
    second_refund_id = second_refund_response.json()['id']

    first_page_response = stripe_client.list_refunds(
        payment_intent_id=payment_intent_id,
        limit=1,
    )

    assert first_page_response.status_code == HTTPStatus.OK, first_page_response.text
    first_page = first_page_response.json()
    assert first_page['object'] == StripeObjectType.LIST
    assert first_page['has_more'] is True
    assert len(first_page['data']) == 1
    assert first_page['data'][0]['id'] == second_refund_id
    assert first_page['data'][0]['payment_intent'] == payment_intent_id

    second_page_response = stripe_client.list_refunds(
        payment_intent_id=payment_intent_id,
        limit=1,
        starting_after=second_refund_id,
    )

    assert second_page_response.status_code == HTTPStatus.OK, second_page_response.text
    second_page = second_page_response.json()
    assert second_page['object'] == StripeObjectType.LIST
    assert second_page['has_more'] is False
    assert len(second_page['data']) == 1
    assert second_page['data'][0]['id'] == first_refund_id
    assert second_page['data'][0]['payment_intent'] == payment_intent_id
    assert first_page['data'][0]['id'] != second_page['data'][0]['id']


@pytest.mark.regression
@pytest.mark.parametrize(
    'amount',
    [
        pytest.param(0, id='zero'),
        pytest.param(-1, id='negative'),
    ],
)
def test_non_positive_refund_amount_is_rejected(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
    amount: int,
) -> None:
    payment_response = stripe_client.create_payment_intent(
        amount=1000,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert payment_response.status_code == HTTPStatus.OK, payment_response.text

    refund_response = stripe_client.create_refund(
        payment_response.json()['id'],
        amount=amount,
    )

    assert refund_response.status_code == HTTPStatus.BAD_REQUEST, refund_response.text
    error = refund_response.json()['error']
    assert error['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert error['param'] == StripeErrorParam.AMOUNT


@pytest.mark.regression
def test_remaining_payment_amount_can_be_fully_refunded(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    payment_response = stripe_client.create_payment_intent(
        amount=1500,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert payment_response.status_code == HTTPStatus.OK, payment_response.text
    payment_intent_id = payment_response.json()['id']

    first_refund_response = stripe_client.create_refund(payment_intent_id, amount=500)
    second_refund_response = stripe_client.create_refund(payment_intent_id, amount=1000)

    assert first_refund_response.status_code == HTTPStatus.OK, first_refund_response.text
    assert second_refund_response.status_code == HTTPStatus.OK, second_refund_response.text

    first_refund_data = first_refund_response.json()
    second_refund_data = second_refund_response.json()
    assert first_refund_data['amount'] == 500
    assert second_refund_data['amount'] == 1000
    assert first_refund_data['id'] != second_refund_data['id']
    assert first_refund_data['status'] == RefundStatus.SUCCEEDED
    assert second_refund_data['status'] == RefundStatus.SUCCEEDED


@pytest.mark.regression
def test_refund_rejects_amount_above_remaining_balance(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    payment_response = stripe_client.create_payment_intent(
        amount=1500,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert payment_response.status_code == HTTPStatus.OK, payment_response.text
    payment_intent_id = payment_response.json()['id']

    first_refund_response = stripe_client.create_refund(payment_intent_id, amount=1000)
    assert first_refund_response.status_code == HTTPStatus.OK, first_refund_response.text

    second_refund_response = stripe_client.create_refund(payment_intent_id, amount=600)

    assert second_refund_response.status_code == HTTPStatus.BAD_REQUEST, second_refund_response.text
    error = second_refund_response.json()['error']
    assert error['type'] == StripeErrorType.INVALID_REQUEST_ERROR

    list_response = stripe_client.list_refunds(payment_intent_id=payment_intent_id)
    assert list_response.status_code == HTTPStatus.OK, list_response.text
    refunds = list_response.json()['data']
    assert len(refunds) == 1
    assert refunds[0]['id'] == first_refund_response.json()['id']


@pytest.mark.regression
def test_payment_without_successful_charge_cannot_be_refunded(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    payment_response = stripe_client.create_payment_intent(
        amount=1000,
        metadata=test_metadata,
    )
    assert payment_response.status_code == HTTPStatus.OK, payment_response.text
    payment_intent = payment_response.json()
    assert payment_intent['status'] == PaymentIntentStatus.REQUIRES_PAYMENT_METHOD

    refund_response = stripe_client.create_refund(payment_intent['id'])

    assert refund_response.status_code == HTTPStatus.BAD_REQUEST, refund_response.text
    assert refund_response.json()['error']['type'] == StripeErrorType.INVALID_REQUEST_ERROR

    cancel_response = stripe_client.cancel_payment_intent(payment_intent['id'])
    assert cancel_response.status_code == HTTPStatus.OK, cancel_response.text


@pytest.mark.regression
def test_idempotency_key_prevents_duplicate_refunds(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    payment_response = stripe_client.create_payment_intent(
        amount=1000,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert payment_response.status_code == HTTPStatus.OK, payment_response.text
    payment_intent_id = payment_response.json()['id']
    idempotency_key = str(uuid4())

    first_refund_response = stripe_client.create_refund(
        payment_intent_id,
        amount=400,
        idempotency_key=idempotency_key,
    )
    second_refund_response = stripe_client.create_refund(
        payment_intent_id,
        amount=400,
        idempotency_key=idempotency_key,
    )

    assert first_refund_response.status_code == HTTPStatus.OK, first_refund_response.text
    assert second_refund_response.status_code == HTTPStatus.OK, second_refund_response.text

    first_refund_data = first_refund_response.json()
    second_refund_data = second_refund_response.json()
    assert first_refund_data['id'] == second_refund_data['id']
    assert first_refund_data['amount'] == 400
    assert second_refund_data['amount'] == 400


@pytest.mark.regression
def test_payment_without_refunds_returns_empty_list(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    payment_response = stripe_client.create_payment_intent(
        amount=1000,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert payment_response.status_code == HTTPStatus.OK, payment_response.text

    list_response = stripe_client.list_refunds(
        payment_intent_id=payment_response.json()['id'],
    )

    assert list_response.status_code == HTTPStatus.OK, list_response.text
    refunds = list_response.json()
    assert refunds['object'] == StripeObjectType.LIST
    assert refunds['data'] == []
    assert refunds['has_more'] is False


@pytest.mark.regression
def test_refund_list_rejects_nonexistent_cursor(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    payment_response = stripe_client.create_payment_intent(
        amount=1000,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert payment_response.status_code == HTTPStatus.OK, payment_response.text

    list_response = stripe_client.list_refunds(
        payment_intent_id=payment_response.json()['id'],
        starting_after=NONEXISTENT_REFUND_ID,
    )

    assert list_response.status_code == HTTPStatus.BAD_REQUEST, list_response.text
    error = list_response.json()['error']
    assert error['type'] == StripeErrorType.INVALID_REQUEST_ERROR
    assert error['code'] == StripeErrorCode.RESOURCE_MISSING
    assert error['param'] == StripeErrorParam.STARTING_AFTER


@pytest.mark.regression
def test_refund_list_does_not_leak_data_with_cursor_from_another_payment(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    first_payment_response = stripe_client.create_payment_intent(
        amount=1000,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    second_payment_response = stripe_client.create_payment_intent(
        amount=1000,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert first_payment_response.status_code == HTTPStatus.OK, first_payment_response.text
    assert second_payment_response.status_code == HTTPStatus.OK, second_payment_response.text
    first_payment_id = first_payment_response.json()['id']
    second_payment_id = second_payment_response.json()['id']

    first_refund_response = stripe_client.create_refund(first_payment_id, amount=400)
    second_refund_response = stripe_client.create_refund(second_payment_id, amount=400)
    assert first_refund_response.status_code == HTTPStatus.OK, first_refund_response.text
    assert second_refund_response.status_code == HTTPStatus.OK, second_refund_response.text
    foreign_refund_id = second_refund_response.json()['id']

    list_response = stripe_client.list_refunds(
        payment_intent_id=first_payment_id,
        starting_after=foreign_refund_id,
    )

    assert list_response.status_code == HTTPStatus.OK, list_response.text
    refunds = list_response.json()
    assert refunds['object'] == StripeObjectType.LIST
    assert all(refund['payment_intent'] == first_payment_id for refund in refunds['data'])
    assert foreign_refund_id not in {refund['id'] for refund in refunds['data']}


@pytest.mark.regression
def test_page_after_last_refund_is_empty(
    stripe_client: StripeApiClient,
    test_metadata: dict[str, str],
) -> None:
    payment_response = stripe_client.create_payment_intent(
        amount=1000,
        payment_method=StripeTestPaymentMethod.VISA,
        confirm=True,
        metadata=test_metadata,
    )
    assert payment_response.status_code == HTTPStatus.OK, payment_response.text
    payment_intent_id = payment_response.json()['id']
    refund_response = stripe_client.create_refund(payment_intent_id, amount=400)
    assert refund_response.status_code == HTTPStatus.OK, refund_response.text

    final_page_response = stripe_client.list_refunds(
        payment_intent_id=payment_intent_id,
        starting_after=refund_response.json()['id'],
    )

    assert final_page_response.status_code == HTTPStatus.OK, final_page_response.text
    final_page = final_page_response.json()
    assert final_page['object'] == StripeObjectType.LIST
    assert final_page['data'] == []
    assert final_page['has_more'] is False
