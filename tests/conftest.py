from uuid import uuid4

import pytest

from tests.api.clients.stripe_client import StripeApiClient
from tests.api.constants import TEST_SUITE_NAME
from tests.config import StripeConfig, load_config


@pytest.fixture(scope='session')
def stripe_config() -> StripeConfig:
    return load_config()


@pytest.fixture
def stripe_client(stripe_config: StripeConfig) -> StripeApiClient:
    return StripeApiClient(stripe_config)


@pytest.fixture
def test_metadata(request: pytest.FixtureRequest) -> dict[str, str]:
    return {
        'test_suite': TEST_SUITE_NAME,
        'test_case': request.node.name[:200],
        'run_id': uuid4().hex,
    }
