"""Deterministic compliance rules engine.

Pure Python, no LLM, no AWS credentials required. This is intentional:
in regulated contexts the *judgment* of whether a record violates a rule
must be reproducible and auditable. Agents extract and explain; rules decide.

Supported rule types:
    required_field       field must be present and non-empty
    regex                field value must match a pattern
    numeric_range        field value must be a number within [min, max]
    enum                 field value must be one of allowed values
    conditional_required if `if_field` is present/non-empty, `then_field` is required
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field as dc_field
from enum import Enum
from pathlib import Path
from typing import Any

import yaml


class Severity(str, Enum):
    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"


@dataclass(frozen=True)
class Finding:
    rule_id: str
    passed: bool
    severity: Severity
    field: str
    message: str
    # Illustrative regulatory-framework tags carried from the rule definition
    # (e.g. "21 CFR 211.192", "ALCOA+ Attributable"). They make every finding
    # traceable to the public GMP concept the rule is modeled on.
    frameworks: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "passed": self.passed,
            "severity": self.severity.value,
            "field": self.field,
            "message": self.message,
            "frameworks": list(self.frameworks),
        }


@dataclass
class RulesEngine:
    name: str
    rules: list[dict[str, Any]] = dc_field(default_factory=list)

    @classmethod
    def from_yaml(cls, path: str | Path) -> "RulesEngine":
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        return cls(name=data["name"], rules=data.get("rules", []))

    def evaluate(self, record: dict[str, Any]) -> list[Finding]:
        findings: list[Finding] = []
        for rule in self.rules:
            findings.append(self._apply(rule, record))
        return findings

    def failures(self, record: dict[str, Any]) -> list[Finding]:
        return [f for f in self.evaluate(record) if not f.passed]

    # ------------------------------------------------------------------

    def _apply(self, rule: dict[str, Any], record: dict[str, Any]) -> Finding:
        rtype = rule["type"]
        handler = getattr(self, f"_check_{rtype}", None)
        if handler is None:
            raise ValueError(f"Unknown rule type: {rtype!r} (rule {rule.get('id')})")
        passed, message = handler(rule, record)
        return Finding(
            rule_id=rule["id"],
            passed=passed,
            severity=Severity(rule.get("severity", "major")),
            field=rule.get("field", rule.get("then_field", "")),
            message=message if not passed else "ok",
            frameworks=tuple(rule.get("frameworks", ())),
        )

    @staticmethod
    def _value(record: dict[str, Any], field: str) -> Any:
        value = record.get(field)
        if isinstance(value, str):
            value = value.strip()
        return value if value not in ("", None, []) else None

    def _check_required_field(self, rule, record):
        if self._value(record, rule["field"]) is None:
            return False, rule.get("message", f"Required field '{rule['field']}' is missing or empty")
        return True, "ok"

    def _check_regex(self, rule, record):
        value = self._value(record, rule["field"])
        if value is None:
            return False, f"Field '{rule['field']}' missing; cannot match pattern"
        if not re.fullmatch(rule["pattern"], str(value)):
            return False, rule.get(
                "message", f"Field '{rule['field']}' value {value!r} does not match {rule['pattern']!r}"
            )
        return True, "ok"

    def _check_numeric_range(self, rule, record):
        value = self._value(record, rule["field"])
        if value is None:
            return False, f"Field '{rule['field']}' missing; cannot check range"
        try:
            number = float(value)
        except (TypeError, ValueError):
            return False, f"Field '{rule['field']}' value {value!r} is not numeric"
        lo, hi = rule.get("min"), rule.get("max")
        if lo is not None and number < lo:
            return False, rule.get("message", f"{rule['field']}={number} below minimum {lo}")
        if hi is not None and number > hi:
            return False, rule.get("message", f"{rule['field']}={number} above maximum {hi}")
        return True, "ok"

    def _check_enum(self, rule, record):
        value = self._value(record, rule["field"])
        allowed = rule["allowed"]
        if value is None or str(value) not in [str(a) for a in allowed]:
            return False, rule.get("message", f"Field '{rule['field']}' value {value!r} not in {allowed}")
        return True, "ok"

    def _check_conditional_required(self, rule, record):
        trigger = self._value(record, rule["if_field"])
        if trigger is None:
            return True, "ok"
        if self._value(record, rule["then_field"]) is None:
            return False, rule.get(
                "message",
                f"'{rule['if_field']}' is present, so '{rule['then_field']}' is mandatory",
            )
        return True, "ok"


def summarize(findings: list[Finding]) -> dict[str, Any]:
    """Machine-readable verdict used by evals and the audit agent."""
    failures = [f for f in findings if not f.passed]
    return {
        "total_rules": len(findings),
        "failed": len(failures),
        "critical_failures": sum(1 for f in failures if f.severity == Severity.CRITICAL),
        "verdict": "REJECTED" if any(f.severity == Severity.CRITICAL for f in failures) else (
            "NEEDS_REVIEW" if failures else "APPROVED"
        ),
        "findings": [f.to_dict() for f in failures],
    }
