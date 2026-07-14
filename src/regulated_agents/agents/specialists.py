"""Specialist agents and tools (agents-as-tools pattern).

Three specialists, three deliberate design choices:

1. extract_record  -- LLM agent. Unstructured documents are where LLMs earn
   their keep; output is constrained to strict JSON.
2. validate_record -- NOT an agent. Deterministic rules engine wrapped as a
   plain tool. Compliance verdicts must be reproducible; an LLM never decides
   pass/fail here.
3. write_audit_summary -- LLM agent. Turns machine findings into a
   human-readable audit narrative, citing rule IDs.
"""

from __future__ import annotations

import json
from pathlib import Path

from strands import Agent, tool

from ..config import make_model
from ..parsing import parse_batch_record
from ..rules import RulesEngine
from ..rules.engine import summarize
from ..tracing import AuditTrail

_RULESET = Path(__file__).resolve().parents[1] / "rules" / "rulesets" / "pharma_batch_record.yaml"

_trail = AuditTrail()

EXTRACTOR_PROMPT = """You are a document extraction specialist for regulated
manufacturing records. Extract the following fields from the document and
return ONLY a JSON object, no prose:

batch_id, product_name, manufacturing_date, storage_temp_c, qa_signature,
production_signature, batch_status, deviations, capa_reference

Rules: use null for absent fields; never invent values; treat "N/A", "none",
"pending", "-" as null; keep original value text otherwise."""

AUDITOR_PROMPT = """You are a QA audit reporter. You receive machine-generated
compliance findings (JSON) for a batch record. Write a concise audit summary:
verdict first, then each failed rule as one line citing its rule ID, severity,
and what must be remediated. Do not soften critical findings. Do not add
findings that are not in the input."""


@tool
def extract_record(document: str) -> str:
    """Extract structured fields from a batch record document. Returns JSON."""
    _trail.emit("extractor", "extract.start", doc_digest=AuditTrail.digest(document))
    agent = Agent(model=make_model(), system_prompt=EXTRACTOR_PROMPT)
    result = str(agent(document))
    _trail.emit("extractor", "extract.done")
    return result


@tool
def validate_record(record_json: str) -> str:
    """Validate an extracted record against the compliance ruleset.

    Deterministic: same input always yields the same findings. Returns a JSON
    verdict with failed rules.
    """
    record = json.loads(record_json)
    engine = RulesEngine.from_yaml(_RULESET)
    verdict = summarize(engine.evaluate(record))
    _trail.emit(
        "validator",
        "validate.done",
        ruleset=engine.name,
        verdict=verdict["verdict"],
        failed=verdict["failed"],
        failed_rules=[f["rule_id"] for f in verdict["findings"]],
        frameworks=sorted({fw for f in verdict["findings"] for fw in f["frameworks"]}),
    )
    return json.dumps(verdict, ensure_ascii=False)


@tool
def write_audit_summary(verdict_json: str) -> str:
    """Turn a machine verdict into a human-readable audit summary."""
    _trail.emit("auditor", "summary.start")
    agent = Agent(model=make_model(), system_prompt=AUDITOR_PROMPT)
    result = str(agent(verdict_json))
    _trail.emit("auditor", "summary.done")
    return result


def review_document_offline(document: str, trail: AuditTrail | None = None) -> dict:
    """Full pipeline without any LLM: deterministic parser + rules engine.

    This is what CI and evals run. It is also the fallback path if model
    access is unavailable, which in regulated settings is a feature.

    Emits one audit event per step (parse, validate, done) so the eval
    harness can assert the trajectory deterministically: the rules engine
    ran before the verdict was recorded, and the recorded verdict is the
    validator's, unmodified.
    """
    trail = trail or _trail
    trail.emit("offline", "review.start", doc_digest=AuditTrail.digest(document))
    record = parse_batch_record(document)
    trail.emit("parser", "parse.done", fields=sorted(record))
    engine = RulesEngine.from_yaml(_RULESET)
    verdict = summarize(engine.evaluate(record))
    trail.emit(
        "validator",
        "validate.done",
        ruleset=engine.name,
        verdict=verdict["verdict"],
        failed=verdict["failed"],
        failed_rules=[f["rule_id"] for f in verdict["findings"]],
        frameworks=sorted({fw for f in verdict["findings"] for fw in f["frameworks"]}),
    )
    trail.emit("offline", "review.done", verdict=verdict["verdict"], failed=verdict["failed"])
    return {"record": record, **verdict}
