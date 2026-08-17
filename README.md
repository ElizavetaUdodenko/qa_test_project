# QA Test Project: Stripe API

This repository demonstrates black-box API test automation against the real
Stripe API in its isolated test environment. No live payments or real card
details are used.

## What the suite covers

- successful Visa, Mastercard, American Express, and Discover payments through
  the Payment Intents API;
- retrieval and cancellation of a PaymentIntent;
- full and partial manual capture, uncaptured cancellation, and invalid capture attempts;
- manual-capture amount boundaries, invalid states, and idempotent capture replay;
- invalid lifecycle operations and missing-resource responses;
- successful idempotent replay, parameter conflicts, validation retries, and
  independent requests with different idempotency keys;
- idempotency key limits, cross-endpoint conflicts, cached errors, and metadata conflicts;
- generic card decline and insufficient-funds decline;
- request validation for zero and negative amounts and an unsupported currency;
- PaymentIntent confirmation without a PaymentMethod and rejection of an
  incompatible non-card PaymentMethod;
- malformed and well-formed-but-nonexistent PaymentIntent ID handling;
- 3D Secure required-action state, retrieval, manual-capture blocking,
  action-as-error, processing-error-card API boundary, and unsupported-card behavior;
- full and partial refunds of successful payments, including an excessive-refund error;
- refund amount boundaries, remaining-balance handling, and idempotent refund creation;
- filtered refund listing with cursor-based pagination;
- empty-list, invalid-cursor, and filter-isolation pagination behavior;
- retrieval of a refund by ID;
- authentication failure with an invalid secret key.

The tests use Stripe test PaymentMethods such as `pm_card_visa`. Test objects
are tagged with `test_suite`, `test_case`, and a unique `run_id` in Stripe
metadata so that they are easy to identify in the Dashboard.

## Project structure

```text
tests/
  api/
    constants.py              Stripe domain constants and test values
    clients/
      base_client.py          Shared HTTP client
      stripe_client.py        Stripe endpoint client
    test_authentication.py    API-key validation
    test_3d_secure.py         3D Secure API-boundary scenarios
    test_payment_errors.py    Decline and validation scenarios
    test_payment_intents.py   PaymentIntent lifecycle and idempotency
    test_manual_capture.py    Separate authorization and capture scenarios
    test_refunds.py           Full and partial refund scenarios
  config.py                   Environment-based configuration
  conftest.py                 Reusable fixtures and test metadata
.env.example                  Safe configuration template
pyproject.toml                Dependencies and tool configuration
uv.lock                       Reproducible dependency lockfile
allure-results/               Generated Allure data (Git-ignored)
allure-report/                Generated Allure HTML report (Git-ignored)
```

## Local setup

Install `uv`, synchronize the environment, and create a local configuration:

```bash
uv sync --locked
cp .env.example .env
```

Add your Stripe test secret key to `.env`:

```dotenv
STRIPE_SECRET_KEY=sk_test_your_key_here
```

Never commit `.env` or a real API key. The configuration rejects live keys and
accepts only keys beginning with `sk_test_`.

Run the full suite:

```bash
uv run --locked --no-sync pytest -v
```

The project includes `pytest-xdist` for parallel test execution. Start with two
worker processes when running the full suite against Stripe:

```bash
uv run --locked --no-sync pytest -n 2 --dist load -v
```

`pytest-xdist` distributes separate test cases between workers. Requests inside
one lifecycle test, such as create, capture, and refund, still run in their
required order. Avoid using a large number of workers: Stripe test environments
have stricter rate limits, and excessive concurrency can produce HTTP 429
responses.

Run smoke or regression tests:

```bash
uv run --locked --no-sync pytest -m smoke -v
uv run --locked --no-sync pytest -m regression -v
```

Markers can also be combined with parallel execution:

```bash
uv run --locked --no-sync pytest -m smoke -n 2 --dist load -v
uv run --locked --no-sync pytest -m regression -n 2 --dist load -v
```

Generate Allure results:

```bash
uv run --locked --no-sync pytest -v --alluredir=allure-results
```

The Dev Container installs the pinned Allure 3 CLI automatically. Generate a
static HTML report and open it in a local server:

```bash
allure generate allure-results --clean -o allure-report
allure open allure-report
```

For a temporary report without keeping the generated HTML directory, run
`allure serve allure-results`.

The generated `allure-results/` and `allure-report/` directories are ignored by
Git. Keep secrets, authorization headers, and unredacted request or response
data out of report attachments.

Run static checks and formatting:

```bash
uv run --locked --no-sync ruff check .
uv run --locked --no-sync ruff format --check .
```

## Docker

The container requires the same local `.env` file:

```bash
docker compose run --rm tests
```

## CI

GitHub Actions expects a repository secret named `STRIPE_SECRET_KEY`. Use a
restricted Stripe test key where possible and never configure a live key.

CI saves an `allure-results` artifact. Download it from a workflow run and use
the Allure command-line tool to render or serve the report.

Stripe test environments have stricter rate limits than live mode. This suite
is designed for functional API checks, not load testing.
