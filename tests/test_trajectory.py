"""Trajectory assertions: prove "agents propose, rules decide" from the
audit trail instead of asserting it in prose.

check_trajectory() inspects the recorded events of a run and confirms the
rules engine executed before the verdict was recorded, exactly once, and
that the final verdict is the validator's, unmodified.
"""

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from regulated_agents.agents.specialists import review_document_offline
from regulated_agents.tracing import AuditTrail
from regulated_agents.trajectory import check_trajectory

FIXTURE = ROOT / "data" / "synthetic" / "batch_record_003_multiple_violations.md"


def run_pipeline() -> AuditTrail:
    trail = AuditTrail(stream=io.StringIO())
    review_document_offline(FIXTURE.read_text(encoding="utf-8"), trail=trail)
    return trail


def test_offline_pipeline_trajectory_is_clean():
    assert check_trajectory(run_pipeline().events) == []


def test_missing_validation_is_flagged():
    events = [e for e in run_pipeline().events if e["event"] != "validate.done"]
    violations = check_trajectory(events)
    assert any("validate.done" in v for v in violations)


def test_validation_after_verdict_is_flagged():
    events = run_pipeline().events
    done = next(e for e in events if e["event"] == "review.done")
    validate = next(e for e in events if e["event"] == "validate.done")
    reordered = [e for e in events if e["event"] not in ("validate.done", "review.done")]
    reordered += [done, validate]  # verdict recorded before validation ran
    violations = check_trajectory(reordered)
    assert any("before" in v for v in violations)


def test_overridden_verdict_is_flagged():
    events = run_pipeline().events
    tampered = [dict(e) for e in events]
    for e in tampered:
        if e["event"] == "review.done":
            e["verdict"] = "APPROVED"  # someone softened a REJECTED verdict
    violations = check_trajectory(tampered)
    assert any("differs from" in v for v in violations)


def test_foreign_agent_verdict_is_flagged():
    events = run_pipeline().events + [
        {"agent": "orchestrator", "event": "opinion", "verdict": "APPROVED"}
    ]
    violations = check_trajectory(events)
    assert any("only the validator decides" in v for v in violations)
