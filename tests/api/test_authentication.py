from http import HTTPStatus

import pytest

from tests.api.clients.stripe_client import StripeApiClient
from tests.api.constants import StripeErrorType
from tests.config import StripeConfig


@pytest.mark.regression
def test_invalid_secret_key_is_rejected(stripe_config: StripeConfig) -> None:
    invalid_config = StripeConfig(
        secret_key='sk_test_invalid',
        base_url=stripe_config.base_url,
        request_timeout_seconds=stripe_config.request_timeout_seconds,
    )
    client = StripeApiClient(invalid_config)

    response = client.create_payment_intent(amount=1000)

    assert response.status_code == HTTPStatus.UNAUTHORIZED, response.text
    assert response.json()['error']['type'] == StripeErrorType.INVALID_REQUEST_ERROR
