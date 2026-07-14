"""Model provider selection.

Default: Amazon Bedrock (the deployment target). For local development
without an AWS account, set MODEL_PROVIDER=anthropic and ANTHROPIC_API_KEY
(requires the 'anthropic' extra: pip install -e ".[anthropic]").
"""

from __future__ import annotations

import os


def make_model():
    provider = os.getenv("MODEL_PROVIDER", "bedrock").lower()

    if provider == "anthropic":
        from strands.models.anthropic import AnthropicModel

        return AnthropicModel(
            model_id=os.getenv("ANTHROPIC_MODEL_ID", "claude-sonnet-4-5"),
            max_tokens=int(os.getenv("MAX_TOKENS", "4096")),
        )

    from strands.models import BedrockModel

    model_id = os.getenv("BEDROCK_MODEL_ID")
    if model_id:
        return BedrockModel(model_id=model_id)
    return BedrockModel()  # SDK default (Claude on Bedrock)
