"""Every rule carries regulatory-framework tags, and tags flow into findings.

The tags are illustrative mappings to public GMP concepts (21 CFR, EU GMP,
ICH Q10, ALCOA+). What matters architecturally is traceability: a failed
finding must tell you which concept it enforces, all the way into the
audit trail.
"""

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from regulated_agents.rules import RulesEngine
from regulated_agents.rules.engine import summarize

RULESET = ROOT / "src" / "regulated_agents" / "rules" / "rulesets" / "pharma_batch_record.yaml"


def test_every_rule_has_framework_tags():
    rules = yaml.safe_load(RULESET.read_text(encoding="utf-8"))["rules"]
    untagged = [r["id"] for r in rules if not r.get("frameworks")]
    assert not untagged, f"rules without framework tags: {untagged}"


def test_framework_tags_are_nonempty_strings():
    rules = yaml.safe_load(RULESET.read_text(encoding="utf-8"))["rules"]
    for rule in rules:
        for tag in rule["frameworks"]:
            assert isinstance(tag, str) and tag.strip(), f"bad tag in {rule['id']}: {tag!r}"


def test_failed_findings_carry_frameworks():
    engine = RulesEngine.from_yaml(RULESET)
    verdict = summarize(engine.evaluate({}))  # empty record fails required fields
    assert verdict["findings"], "empty record should produce findings"
    for finding in verdict["findings"]:
        assert finding["frameworks"], f"{finding['rule_id']} finding lost its framework tags"


def test_finding_to_dict_includes_frameworks():
    engine = RulesEngine.from_yaml(RULESET)
    finding = engine.evaluate({})[0].to_dict()
    assert "frameworks" in finding
    assert isinstance(finding["frameworks"], list)
