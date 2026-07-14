"""Deterministic trajectory assertions over audit-trail events.

"Agents propose, rules decide" is an architectural claim. These checks prove
it per run, from the recorded audit trail, with no LLM and no credentials:

1. The parser or extractor ran before the validator.
2. The validator (deterministic rules engine) emitted exactly one verdict.
3. The final recorded verdict is byte-identical to the validator's verdict;
   nothing downstream overrode, softened, or re-decided it.
4. No agent other than the validator introduced a verdict.

Used by the eval harness (gates CI) and by unit tests.
"""

from __future__ import annotations

from typing import Any

# Agents allowed to carry a verdict in an audit event. "validator" decides;
# "offline" merely records the validator's verdict at pipeline close, which
# check_trajectory verifies is unmodified.
_VERDICT_SOURCES = {"validator", "offline"}


def check_trajectory(events: list[dict[str, Any]]) -> list[str]:
    """Return a list of trajectory violations. Empty list means the run is clean."""
    violations: list[str] = []

    validate_idx = [i for i, e in enumerate(events) if e.get("event") == "validate.done"]
    extract_idx = [
        i for i, e in enumerate(events) if e.get("event") in ("parse.done", "extract.done")
    ]
    done_idx = [i for i, e in enumerate(events) if e.get("event") == "review.done"]

    if len(validate_idx) != 1:
        violations.append(
            f"expected exactly one validate.done event, found {len(validate_idx)}"
        )
        return violations  # every later check depends on a single validation

    v = validate_idx[0]
    if events[v].get("agent") != "validator":
        violations.append(
            f"validate.done emitted by {events[v].get('agent')!r}, not the validator"
        )

    if not extract_idx:
        violations.append("no parse.done or extract.done event before validation")
    elif min(extract_idx) > v:
        violations.append("validation ran before any extraction/parsing step")

    if not done_idx:
        violations.append("no review.done event; run did not record a final verdict")
    else:
        d = done_idx[-1]
        if d < v:
            violations.append("review.done recorded before validate.done")
        if events[d].get("verdict") != events[v].get("verdict"):
            violations.append(
                f"final verdict {events[d].get('verdict')!r} differs from "
                f"validator verdict {events[v].get('verdict')!r}"
            )

    for e in events:
        if "verdict" in e and e.get("agent") not in _VERDICT_SOURCES:
            violations.append(
                f"agent {e.get('agent')!r} emitted a verdict; only the validator decides"
            )

    return violations
