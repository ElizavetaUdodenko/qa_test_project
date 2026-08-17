from http import HTTPMethod
from typing import Any

import requests

from tests.api.clients.base_client import BaseApiClient
from tests.api.constants import (
    DEFAULT_CURRENCY,
    BankAccountHolderType,
    BankAccountType,
    PaymentMethodType,
)


class StripeApiClient(BaseApiClient):
    VERSION = 'v1'
    PAYMENT_INTENTS_PATH = f'/{VERSION}/payment_intents'
    PAYMENT_METHODS_PATH = f'/{VERSION}/payment_methods'
    REFUNDS_PATH = f'/{VERSION}/refunds'

    def create_payment_intent(
        self,
        *,
        amount: int,
        currency: str = DEFAULT_CURRENCY,
        payment_method: str | None = None,
        confirm: bool = False,
        capture_method: str | None = None,
        error_on_requires_action: bool = False,
        request_three_d_secure: str | None = None,
        idempotency_key: str | None = None,
        metadata: dict[str, str] | None = None,
    ) -> requests.Response:
        data: dict[str, Any] = {
            'amount': amount,
            'currency': currency,
            'payment_method_types[]': PaymentMethodType.CARD,
        }
        if payment_method:
            data['payment_method'] = payment_method
        if confirm:
            data['confirm'] = 'true'
        if capture_method:
            data['capture_method'] = capture_method
        if error_on_requires_action:
            data['error_on_requires_action'] = 'true'
        if request_three_d_secure:
            data['payment_method_options[card][request_three_d_secure]'] = request_three_d_secure
        for key, value in (metadata or {}).items():
            data[f'metadata[{key}]'] = value

        headers = {'Idempotency-Key': idempotency_key} if idempotency_key else None
        return self.request(
            HTTPMethod.POST,
            self.PAYMENT_INTENTS_PATH,
            data=data,
            headers=headers,
        )

    def retrieve_payment_intent(self, payment_intent_id: str) -> requests.Response:
        return self.request(HTTPMethod.GET, f'{self.PAYMENT_INTENTS_PATH}/{payment_intent_id}')

    def cancel_payment_intent(self, payment_intent_id: str) -> requests.Response:
        return self.request(
            HTTPMethod.POST,
            f'{self.PAYMENT_INTENTS_PATH}/{payment_intent_id}/cancel',
        )

    def capture_payment_intent(
        self,
        payment_intent_id: str,
        *,
        amount_to_capture: int | None = None,
        idempotency_key: str | None = None,
    ) -> requests.Response:
        data = {'amount_to_capture': amount_to_capture} if amount_to_capture is not None else None
        headers = {'Idempotency-Key': idempotency_key} if idempotency_key else None
        return self.request(
            HTTPMethod.POST,
            f'{self.PAYMENT_INTENTS_PATH}/{payment_intent_id}/capture',
            data=data,
            headers=headers,
        )

    def retrieve_payment_method(self, payment_method_id: str) -> requests.Response:
        return self.request(HTTPMethod.GET, f'{self.PAYMENT_METHODS_PATH}/{payment_method_id}')

    def create_us_bank_account_payment_method(
        self,
        *,
        routing_number: str,
        account_number: str,
        account_holder_name: str,
        metadata: dict[str, str] | None = None,
    ) -> requests.Response:
        data: dict[str, Any] = {
            'type': PaymentMethodType.US_BANK_ACCOUNT,
            'us_bank_account[routing_number]': routing_number,
            'us_bank_account[account_number]': account_number,
            'us_bank_account[account_holder_type]': BankAccountHolderType.INDIVIDUAL,
            'us_bank_account[account_type]': BankAccountType.CHECKING,
            'billing_details[name]': account_holder_name,
        }
        for key, value in (metadata or {}).items():
            data[f'metadata[{key}]'] = value

        return self.request(HTTPMethod.POST, self.PAYMENT_METHODS_PATH, data=data)

    def create_refund(
        self,
        payment_intent_id: str,
        *,
        amount: int | None = None,
        idempotency_key: str | None = None,
    ) -> requests.Response:
        data: dict[str, Any] = {'payment_intent': payment_intent_id}
        if amount is not None:
            data['amount'] = amount

        headers = {'Idempotency-Key': idempotency_key} if idempotency_key else None
        return self.request(
            HTTPMethod.POST,
            self.REFUNDS_PATH,
            data=data,
            headers=headers,
        )

    def retrieve_refund(self, refund_id: str) -> requests.Response:
        return self.request(HTTPMethod.GET, f'{self.REFUNDS_PATH}/{refund_id}')

    def list_refunds(
        self,
        *,
        payment_intent_id: str,
        limit: int | None = None,
        starting_after: str | None = None,
    ) -> requests.Response:
        params: dict[str, Any] = {'payment_intent': payment_intent_id}
        if limit is not None:
            params['limit'] = limit
        if starting_after:
            params['starting_after'] = starting_after

        return self.request(HTTPMethod.GET, self.REFUNDS_PATH, params=params)
