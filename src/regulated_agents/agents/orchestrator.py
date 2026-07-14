"""Orchestrator agent.

Coordinates the specialists via the agents-as-tools pattern: the orchestrator
is the only agent the caller talks to; it decides when to extract, validate,
and report. The compliance verdict itself always comes from the deterministic
validator tool, never from the orchestrator's own judgment.
"""

from __future__ import annotations

from strands import Agent

from ..config import make_model
from .specialists import extract_record, validate_record, write_audit_summary

ORCHESTRATOR_PROMPT = """You are the review coordinator for regulated batch
records. For every document you receive:

1. Call extract_record to get structured fields.
2. Call validate_record with the extracted JSON. The verdict it returns is
   final and authoritative; you must never override, soften, or second-guess it.
3. Call write_audit_summary with the verdict.
4. Return the audit summary, prefixed with the verdict line.

Never skip validation. Never fabricate fields. If extraction fails, say so
explicitly and stop."""


def build_orchestrator() -> Agent:
    return Agent(
        model=make_model(),
        system_prompt=ORCHESTRATOR_PROMPT,
        tools=[extract_record, validate_record, write_audit_summary],
    )


def review_document(document: str) -> str:
    """Agentic entrypoint: full LLM pipeline (requires model access)."""
    orchestrator = build_orchestrator()
    return str(orchestrator(f"Review this batch record:\n\n{document}"))
