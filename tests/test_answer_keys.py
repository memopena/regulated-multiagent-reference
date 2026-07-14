"""Answer keys: the seeded-deviation manifest is complete, consistent, and
the offline pipeline recovers it with perfect recall and precision.

The manifest (data/synthetic/answer_keys.yaml) is the published ground truth
for the synthetic fixtures. These tests keep it honest in three directions:
it covers every fixture, it agrees with the eval cases, and the pipeline
finds exactly what was planted (nothing missed, no false alarms).
"""

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from regulated_agents.agents.specialists import review_document_offline

DATA = ROOT / "data" / "synthetic"
RULESET = ROOT / "src" / "regulated_agents" / "rules" / "rulesets" / "pharma_batch_record.yaml"


def load_keys() -> list[dict]:
    return yaml.safe_load((DATA / "answer_keys.yaml").read_text(encoding="utf-8"))["fixtures"]


def load_cases() -> list[dict]:
    return yaml.safe_load((ROOT / "evals" / "cases.yaml").read_text(encoding="utf-8"))["cases"]


def load_rules() -> dict[str, dict]:
    rules = yaml.safe_load(RULESET.read_text(encoding="utf-8"))["rules"]
    return {r["id"]: r for r in rules}


def test_every_fixture_has_an_answer_key():
    keyed = {k["document"] for k in load_keys()}
    fixtures = {f"data/synthetic/{p.name}" for p in DATA.glob("batch_record_*.md")}
    assert fixtures == keyed, f"unkeyed fixtures: {fixtures - keyed}; stale keys: {keyed - fixtures}"


def test_seeded_deviations_reference_real_rules_with_matching_severity():
    rules = load_rules()
    for key in load_keys():
        for deviation in key["seeded_deviations"]:
            rule = rules.get(deviation["violates"])
            assert rule is not None, f"{deviation['id']} violates unknown rule {deviation['violates']}"
            assert deviation["severity"] == rule.get("severity", "major"), (
                f"{deviation['id']} severity {deviation['severity']!r} does not match "
                f"rule {rule['id']} severity {rule.get('severity', 'major')!r}"
            )


def test_answer_keys_agree_with_eval_cases():
    keys = {k["document"]: k for k in load_keys()}
    for case in load_cases():
        seeded = sorted(d["violates"] for d in keys[case["document"]]["seeded_deviations"])
        assert seeded == sorted(case["expected_failed_rules"]), (
            f"{case['name']}: answer key seeds {seeded} but cases.yaml expects "
            f"{sorted(case['expected_failed_rules'])}"
        )


def test_pipeline_recovers_every_key_with_perfect_recall_and_precision():
    for key in load_keys():
        document = (ROOT / key["document"]).read_text(encoding="utf-8")
        outcome = review_document_offline(document)
        detected = {f["rule_id"] for f in outcome["findings"]}
        seeded = {d["violates"] for d in key["seeded_deviations"]}
        assert seeded - detected == set(), f"{key['document']}: missed {seeded - detected}"
        assert detected - seeded == set(), f"{key['document']}: false alarms {detected - seeded}"
