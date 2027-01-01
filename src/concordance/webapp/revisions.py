"""Human review: corrected values and matches chosen by the operator.

The revisions are constraints, never results. Nothing is edited by hand in the output:
the deterministic chain L6 -> L8 is replayed in full with them.

Body of PATCH /api/analyses/{id}/revisions:

    {
      "corrections": {"DN": {"3": {"quantity": "60"}}},
      "matches":     {"PO↔DN": {"assignments": {"0": [2, 4]}, "detached": [5]}}
    }

- corrections  by document type, then by index of the original line: fields rewritten as
               RAW TEXT, under the same rules as L5. They apply to the archived raw
               extraction, then the normalisation (L6) and the solver (L7) run again.
- matches      format of comparison/overrides.py.

The body is the COMPLETE state of the revisions, not a change: it is saved as it is in
`Analysis.revisions`, as an audit trail.
"""

import copy
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from fastapi import HTTPException

from concordance import config
from concordance.comparison import OverrideError, SemanticGate, compare_analysis, comparison_to_dict
from concordance.db import Analysis, new_session
from concordance.db.persistence import fill_comparison, fill_document, fill_report
from concordance.replay import refresh_report
from concordance.stages.normalization import normalize_document
from concordance.validation import report_to_dict, validate_document

NUMERIC_FIELDS = {"unitPrice": "unit price", "discountRate": "discount", "amount": "amount"}
EDITABLE_FIELDS = {"reference", "description", "unit", "quantity", *NUMERIC_FIELDS}


def _check_value(field: str, value: str, i: int):
    """Refuse an invalid value BEFORE touching the data, with a clear message. An empty
    value clears the field."""
    if not value:
        return
    if field == "quantity" and not (value.isascii() and value.isdigit()):
        raise HTTPException(422, f"line {i}: invalid quantity \"{value}\", "
                                 f"a positive whole number is expected")
    if field in NUMERIC_FIELDS:
        label = NUMERIC_FIELDS[field]
        try:
            number = Decimal(value.replace("\u00a0", "").replace(" ", "").replace(",", "."))
        except InvalidOperation:
            raise HTTPException(422, f"line {i}: invalid {label} \"{value}\", "
                                     f"a number is expected") from None
        if number < 0:
            raise HTTPException(422, f"line {i}: negative {label} \"{value}\" refused")
        if field == "discountRate" and number > 100:
            raise HTTPException(422, f"line {i}: discount \"{value}\" out of range (0 to 100)")


def _apply_corrections(raw: dict, corrections: dict) -> dict:
    """Write the corrected fields in the raw extraction, and return
    {index -> {field -> original value}} for the audit trail."""
    originals = {}
    lines = raw.get("lines") or []
    for index, fields in corrections.items():
        if not str(index).isdigit() or int(index) >= len(lines):
            raise HTTPException(422, f"line {index} does not exist")
        if not isinstance(fields, dict):
            raise HTTPException(422, f"correction of line {index}: an object is expected")
        i = int(index)
        for field, value in fields.items():
            if field not in EDITABLE_FIELDS:
                raise HTTPException(422, f"field \"{field}\" cannot be corrected")
            value = "" if value is None else str(value).strip()
            _check_value(field, value, i)
            originals.setdefault(i, {})[field] = lines[i].get(field)
            lines[i][field] = value or None
    return originals


def apply_revisions(analysis_id: int, revisions: dict) -> None:
    """Replay L6 -> L9 with the revisions and save the new state."""
    corrections = revisions.get("corrections") or {}

    with new_session() as session, session.begin():
        analysis = session.get(Analysis, analysis_id)
        if len(analysis.documents) < 2:
            raise HTTPException(409, "Fewer than two documents: nothing to revise")

        validated = {}
        for doc in analysis.documents:
            raw = copy.deepcopy(doc.raw_extraction) or {}
            originals = _apply_corrections(raw, corrections.get(doc.document_type) or {})
            report = validate_document(normalize_document(raw), doc.document_type)
            fill_document(doc, report_to_dict(report), originals)
            validated[doc.document_type] = report.corrected_document

        gate = SemanticGate.load() if config.SEMANTIC_VETO else None
        try:
            comparison = comparison_to_dict(
                compare_analysis(validated, gate, overrides=revisions.get("matches")))
        except OverrideError as exc:
            raise HTTPException(422, f"Revision refused: {exc}") from None

        fill_comparison(analysis, comparison)
        analysis.revisions = revisions or None
        waiting = (comparison["ambiguities"]
                   or any(d.verdict == "review" for d in analysis.documents))
        analysis.status = "needs_review" if waiting else "completed"

        folder = config.OUTPUTS_DIR / Path(analysis.file_name).stem
        summary = refresh_report(folder, comparison)
        if summary:
            (folder / "comparison.json").write_text(
                json.dumps(comparison, ensure_ascii=False, indent=2), encoding="utf-8")
            fill_report(analysis, summary.get("report"))
