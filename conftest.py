"""Root conftest: credential isolation for the whole test suite.

No test in this repo needs credentials, so no test gets them. This upgrades
the "zero-credential CI" claim from convention to enforced invariant: real
AWS and Anthropic credentials are stripped from the environment before any
test runs, and the primary variables are replaced with poison values so an
accidental live call fails fast instead of silently using real keys.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from regulated_agents.isolation import scrub_credentials  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _credential_isolation():
    removed = scrub_credentials()
    if removed:
        print(f"\n[credential-isolation] stripped from env: {', '.join(removed)}")
    yield
