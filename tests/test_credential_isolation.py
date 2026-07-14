"""Credential isolation is active for every test run (root conftest.py).

No test in this repo needs credentials; these tests prove none can get them.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from regulated_agents.isolation import CREDENTIAL_ENV_VARS, POISON, scrub_credentials


def test_primary_credentials_are_poisoned():
    assert os.environ["AWS_ACCESS_KEY_ID"] == POISON
    assert os.environ["AWS_SECRET_ACCESS_KEY"] == POISON
    assert os.environ["ANTHROPIC_API_KEY"] == POISON


def test_credential_fallback_chains_are_blocked():
    assert os.environ["AWS_SHARED_CREDENTIALS_FILE"] == os.devnull
    assert os.environ["AWS_CONFIG_FILE"] == os.devnull
    assert os.environ["AWS_EC2_METADATA_DISABLED"] == "true"


def test_no_real_credential_variables_survive():
    for var in CREDENTIAL_ENV_VARS:
        value = os.environ.get(var)
        assert value in (None, POISON), f"{var} carries a non-poison value"


def test_scrub_removes_planted_credentials():
    env = {"AWS_SESSION_TOKEN": "real-looking-token", "HOME": "/home/x"}
    removed = scrub_credentials(env)
    assert "AWS_SESSION_TOKEN" in removed
    assert env["AWS_ACCESS_KEY_ID"] == POISON
    assert env["HOME"] == "/home/x"
