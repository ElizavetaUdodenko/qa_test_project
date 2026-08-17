import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class StripeConfig:
    secret_key: str
    base_url: str
    request_timeout_seconds: float


def load_config() -> StripeConfig:
    load_dotenv()
    secret_key = os.getenv('STRIPE_SECRET_KEY', '').strip()
    if not secret_key:
        raise RuntimeError(
            'STRIPE_SECRET_KEY is missing. Copy .env.example to .env and add a test key.'
        )
    if not secret_key.startswith('sk_test_'):
        raise RuntimeError('STRIPE_SECRET_KEY must be a Stripe test key starting with sk_test_.')

    return StripeConfig(
        secret_key=secret_key,
        base_url=os.getenv('STRIPE_API_BASE_URL', 'https://api.stripe.com').rstrip('/'),
        request_timeout_seconds=float(os.getenv('REQUEST_TIMEOUT_SECONDS', '15')),
    )
