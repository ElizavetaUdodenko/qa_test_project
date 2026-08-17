from typing import Any

import requests

from tests.api.constants import TEST_SUITE_NAME
from tests.config import StripeConfig


class BaseApiClient:
    def __init__(self, config: StripeConfig) -> None:
        self.config = config
        self.session = requests.Session()
        self.session.auth = (config.secret_key, '')
        self.session.headers.update({'User-Agent': TEST_SUITE_NAME})

    def request(
        self,
        method: str,
        path: str,
        **kwargs: Any,
    ) -> requests.Response:
        return self.session.request(
            method=method,
            url=f'{self.config.base_url}{path}',
            timeout=self.config.request_timeout_seconds,
            **kwargs,
        )
