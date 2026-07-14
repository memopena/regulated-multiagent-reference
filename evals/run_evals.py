#!/usr/bin/env python3
"""Offline evaluation harness. Gates CI; exits non-zero on any failure.

For every case in cases.yaml the deterministic pipeline (parser + rules
engine) is scored four ways:

1. Verdict match      -- exact verdict against cases.yaml.
2. Failed-rule match  -- exact failed rule IDs against cases.yaml.
3. Answer-key scoring -- recall and precision against the seeded-deviation
   manifest in data/synthetic/answer_keys.yaml. Both must be 1.0: every
   planted defect found, no false alarms.
4. Trajectory         -- audit-trail events must prove the rules engine ran
   before the verdict was recorded and that nothing overrode it.

Runs with zero credentials by design; scrub_credentials() enforces it.

Usage:  python evals/run_evals.py [--json results.json]
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from regulated_agents.isolation import scrub_credentials  # noqa: E402

scrub_credentials()  # before any AWS/Anthropic SDK import path can grab real keys

from regulated_agents.agents.specialists import review_document_offline  # noqa: E402
from regulated_agents.tracing import AuditTrail  # noqa: E402
from regulated_agents.trajectory import check_trajectory  # noqa: E402


def load_answer_keys() -> dict[str, dict]:
    data = yaml.safe_load(
        (ROOT / "data" / "synthetic" / "answer_keys.yaml").read_text(encoding="utf-8")
    )
    return {fixture["document"]: fixture for fixture in data["fixtures"]}


def score_against_key(detected: list[str], key: dict) -> dict:
    """Recall and precision of detected rule failures vs seeded deviations."""
    seeded = {d["violates"] for d in key.get("seeded_deviations", [])}
    found = set(detected)
    recall = 1.0 if not seeded else len(seeded & found) / len(seeded)
    precision = 1.0 if not found else len(seeded & found) / len(found)
    return {
        "seeded": sorted(seeded),
        "missed": sorted(seeded - found),
        "false_alarms": sorted(found - seeded),
        "recall": recall,
        "precision": precision,
    }


def run() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", help="write machine-readable results to this path")
    args = parser.parse_args()

    cases = yaml.safe_load((ROOT / "evals" / "cases.yaml").read_text(encoding="utf-8"))["cases"]
    answer_keys = load_answer_keys()
    results, failures = [], 0

    for case in cases:
        document = (ROOT / case["document"]).read_text(encoding="utf-8")

        # Fresh trail per case so trajectory checks see exactly one run.
        trail = AuditTrail(stream=io.StringIO())
        outcome = review_document_offline(document, trail=trail)

        got_verdict = outcome["verdict"]
        got_failed = sorted(f["rule_id"] for f in outcome["findings"])
        want_verdict = case["expected_verdict"]
        want_failed = sorted(case["expected_failed_rules"])

        key = answer_keys.get(case["document"])
        detection = score_against_key(got_failed, key) if key else None
        trajectory_violations = check_trajectory(trail.events)

        checks = {
            "verdict": got_verdict == want_verdict,
            "failed_rules": got_failed == want_failed,
            "recall": detection is None or detection["recall"] == 1.0,
            "precision": detection is None or detection["precision"] == 1.0,
            "trajectory": not trajectory_violations,
        }
        passed = all(checks.values())
        failures += 0 if passed else 1

        results.append(
            {
                "case": case["name"],
                "passed": passed,
                "checks": checks,
                "expected": {"verdict": want_verdict, "failed_rules": want_failed},
                "actual": {"verdict": got_verdict, "failed_rules": got_failed},
                "detection": detection,
                "trajectory_violations": trajectory_violations,
            }
        )

        status = "PASS" if passed else "FAIL"
        det = (
            f" recall={detection['recall']:.2f} precision={detection['precision']:.2f}"
            if detection
            else ""
        )
        print(f"[{status}] {case['name']}: verdict={got_verdict} failed={got_failed}{det}")
        for violation in trajectory_violations:
            print(f"       trajectory: {violation}")

    # Aggregate detection metrics across all seeded deviations.
    seeded_total = sum(len(r["detection"]["seeded"]) for r in results if r["detection"])
    missed_total = sum(len(r["detection"]["missed"]) for r in results if r["detection"])
    false_total = sum(len(r["detection"]["false_alarms"]) for r in results if r["detection"])
    print(
        f"\n{len(cases) - failures}/{len(cases)} eval cases passed | "
        f"seeded deviations detected: {seeded_total - missed_total}/{seeded_total} | "
        f"false alarms: {false_total}"
    )

    if args.json:
        payload = {
            "summary": {
                "cases_passed": len(cases) - failures,
                "cases_total": len(cases),
                "seeded_deviations": seeded_total,
                "seeded_detected": seeded_total - missed_total,
                "false_alarms": false_total,
            },
            "results": results,
        }
        Path(args.json).write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"results written to {args.json}")

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(run())
