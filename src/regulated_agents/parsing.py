"""Deterministic parser for the synthetic batch-record document format.

Exists so the full pipeline (parse -> rules -> verdict) can run offline,
in CI, with zero credentials. In agentic mode the extractor agent replaces
this parser for messy real-world documents; the rules engine downstream
is identical in both modes. See docs/architecture.md.
"""

from __future__ import annotations

import re
from typing import Any

# Lines like "- **Batch ID:** B-2026-041" or "Batch ID: B-2026-041"
# (markdown bold markers are stripped before matching)
_FIELD_RE = re.compile(r"^\s*(?:[-*]\s*)?([A-Za-z][A-Za-z /()]+?)\s*:\s*(.*?)\s*$")

_FIELD_MAP = {
    "batch id": "batch_id",
    "product": "product_name",
    "manufacturing date": "manufacturing_date",
    "storage temperature (c)": "storage_temp_c",
    "storage temperature": "storage_temp_c",
    "qa signature": "qa_signature",
    "production signature": "production_signature",
    "batch status": "batch_status",
    "deviations": "deviations",
    "capa reference": "capa_reference",
}

_EMPTY_MARKERS = {"", "n/a", "none", "-", "pending", "tbd"}


def parse_batch_record(document: str) -> dict[str, Any]:
    """Extract a normalized record dict from a synthetic batch-record doc."""
    record: dict[str, Any] = {}
    for line in document.splitlines():
        match = _FIELD_RE.match(line.replace("**", ""))
        if not match:
            continue
        label = match.group(1).strip().lower()
        value = match.group(2).strip()
        key = _FIELD_MAP.get(label)
        if key is None:
            continue
        if value.lower() in _EMPTY_MARKERS:
            continue
        record[key] = value
    return record
