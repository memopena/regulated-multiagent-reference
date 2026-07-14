"""Credential isolation for tests and offline evals.

"Zero-credential CI" should be an enforced invariant, not a convention.
scrub_credentials() removes every real credential from the environment and
replaces the common ones with poison values, so any code path that tries to
call AWS or the Anthropic API from a test or offline eval fails fast and
visibly instead of silently using a developer's real keys.

Called from the root conftest.py (all pytest runs) and from
evals/run_evals.py (the offline harness that gates CI).
"""

from __future__ import annotations

import os

CREDENTIAL_ENV_VARS = (
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_SESSION_TOKEN",
    "AWS_PROFILE",
    "AWS_DEFAULT_PROFILE",
    "AWS_BEARER_TOKEN_BEDROCK",
    "ANTHROPIC_API_KEY",
)

POISON = "credential-isolation-active-see-src-regulated_agents-isolation"


def scrub_credentials(environ: os._Environ | dict = os.environ) -> list[str]:
    """Remove real credentials, install poison values. Returns removed var names."""
    removed = [var for var in CREDENTIAL_ENV_VARS if var in environ]
    for var in removed:
        del environ[var]

    # Poison the primary lookups so accidental client construction fails fast.
    environ["AWS_ACCESS_KEY_ID"] = POISON
    environ["AWS_SECRET_ACCESS_KEY"] = POISON
    environ["ANTHROPIC_API_KEY"] = POISON

    # Block the fallback chains: shared config files and instance metadata.
    environ["AWS_SHARED_CREDENTIALS_FILE"] = os.devnull
    environ["AWS_CONFIG_FILE"] = os.devnull
    environ["AWS_EC2_METADATA_DISABLED"] = "true"

    return removed
