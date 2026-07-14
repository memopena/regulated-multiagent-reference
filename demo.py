#!/usr/bin/env python3
"""CLI demo: review a batch record document.

Offline (no credentials):
    python demo.py --offline data/synthetic/batch_record_003_multiple_violations.md

Agentic (Bedrock by default, or MODEL_PROVIDER=anthropic):
    python demo.py data/synthetic/batch_record_002_missing_qa.md
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", help="path to a batch record document")
    parser.add_argument("--offline", action="store_true", help="deterministic pipeline, no LLM")
    args = parser.parse_args()

    document = Path(args.document).read_text(encoding="utf-8")

    if args.offline:
        from regulated_agents.agents.specialists import review_document_offline

        outcome = review_document_offline(document)
        print(json.dumps(outcome, indent=2, ensure_ascii=False))
        return 0 if outcome["verdict"] == "APPROVED" else 2

    from regulated_agents.agents.orchestrator import review_document

    print(review_document(document))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
