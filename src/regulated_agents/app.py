"""Amazon Bedrock AgentCore Runtime entrypoint.

Deploy with the AgentCore CLI (see infra/README.md). Ephemeral by design:
deploy, run the demo/evals, destroy.

Requires the 'agentcore' extra: pip install -e ".[agentcore]"
"""

from __future__ import annotations

from bedrock_agentcore.runtime import BedrockAgentCoreApp

from .agents.orchestrator import review_document
from .agents.specialists import review_document_offline

app = BedrockAgentCoreApp()


@app.entrypoint
def invoke(payload: dict) -> dict:
    """Payload: {"document": "...", "mode": "agentic" | "offline"}"""
    document = payload.get("document", "")
    if not document:
        return {"error": "payload must include 'document'"}

    mode = payload.get("mode", "agentic")
    if mode == "offline":
        return review_document_offline(document)
    return {"summary": review_document(document), "mode": "agentic"}


if __name__ == "__main__":
    app.run()
