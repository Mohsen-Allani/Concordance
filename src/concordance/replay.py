"""Replay of the deterministic stages on documents already extracted.

The extraction (L5) is the only step that costs money and can vary. Keeping it on
disk makes it possible to work again on the normalisation, the validation, the
comparison and the report as often as needed, for free and on the same inputs.
Nothing in this module calls the model.

    concordance compare [folder ...]         replay L6 -> L8
    concordance report  [folder ...]         replay L9 (PDF report)
    concordance revise  folder [file]        replay L8 with revisions

A "folder" is a subfolder of data/outputs/ (the name of the processed PDF).

Format of the revisions file (the indexes are the original lines, shown by
`concordance revise folder` without a file):

    {
      "PO↔DN":      {"assignments": {"0": [2, 4]}, "detached": [5]},
      "PO↔Invoice": {"assignments": {"1": [0]}}
    }
"""

import json
from pathlib import Path

from concordance import config
from concordance.comparison import OverrideError, SemanticGate, compare_analysis, comparison_to_dict
from concordance.comparison.canonical import canonicalize
from concordance.reporting import generate_report
from concordance.stages.normalization import normalize_document
from concordance.validation import validate_document

TYPES = ("PO", "DN", "Invoice")


def output_folders(names: list[str] | None = None) -> list[Path]:
    """The requested analysis folders, or every folder of data/outputs/."""
    if names:
        return [config.OUTPUTS_DIR / n for n in names]
    if not config.OUTPUTS_DIR.is_dir():
        return []
    return sorted(p for p in config.OUTPUTS_DIR.iterdir() if p.is_dir())


def _write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- L6 -> L8

def load_documents(folder: Path):
    """Raw extractions -> validated documents, by type."""
    validated, verdicts = {}, {}
    for path in sorted((folder / "documents").glob("doc_*.json")):
        if path.stem.endswith("_validation"):
            continue
        doc_type = next((t for t in TYPES if path.stem.endswith(t)), None)
        if doc_type is None:
            continue
        raw = json.loads(path.read_text(encoding="utf-8"))
        report = validate_document(normalize_document(raw), doc_type)
        validated[doc_type] = report.corrected_document
        verdicts[doc_type] = (report.verdict, report.confidence)
    return validated, verdicts


def compare_folder(folder: Path, gate=None):
    """Replay L6 -> L8 on a folder and rewrite comparison.json."""
    validated, verdicts = load_documents(folder)
    if len(validated) < 2:
        print(f"{folder.name}: {len(validated)} document(s), nothing to compare")
        return None

    result = compare_analysis(validated, gate)
    out = folder / "comparison.json"
    _write_json(out, comparison_to_dict(result))

    print(f"\n=== {folder.name}")
    for t, (verdict, confidence) in verdicts.items():
        print(f"  {t:8} {verdict} (confidence {confidence})")
    for check in result["header"]:
        if check["status"] != "skipped":
            print(f"  [{check['status']}] {check['name']}: {check['message']}")
    for key, counts in result["summary"].items():
        detail = ", ".join(f"{k} {v}" for k, v in counts.items() if v)
        print(f"  {key}: {detail or 'no product'}")
    print(f"  -> {config.portable(out)}")
    return result


def compare_all(names: list[str] | None = None) -> None:
    gate = SemanticGate.load() if config.SEMANTIC_VETO else None
    for folder in output_folders(names):
        if not (folder / "documents").is_dir():
            print(f"{folder.name}: no documents/ folder")
            continue
        compare_folder(folder, gate)


# --------------------------------------------------------------------- L9

def report_folder(folder: Path) -> Path | None:
    """Replay L9: write report.pdf again from summary.json and comparison.json."""
    summary_path = folder / "summary.json"
    comparison_path = folder / "comparison.json"
    if not comparison_path.is_file():
        print(f"{folder.name}: no comparison.json, run `concordance compare` first")
        return None
    summary = json.loads(summary_path.read_text(encoding="utf-8")) \
        if summary_path.is_file() else {}
    comparison = json.loads(comparison_path.read_text(encoding="utf-8"))
    out = generate_report(summary, comparison, folder / "report.pdf")
    print(f"{folder.name}: -> {config.portable(out)}")
    return out


def report_all(names: list[str] | None = None) -> None:
    for folder in output_folders(names):
        report_folder(folder)


# --------------------------------------------------------------- revisions

def inspect_folder(folder: Path, validated=None) -> None:
    """Lines of each document with their original indexes, then the state of the
    last comparison: everything needed to write a revision."""
    if validated is None:
        validated, _ = load_documents(folder)
    comparison_path = folder / "comparison.json"

    for t, doc in validated.items():
        print(f"\n{t}: {doc.get('number') or 'no number'}")
        for i, line in enumerate(doc.get("lines") or []):
            ref = line.get("reference") or "-"
            print(f"  [{i}] {ref:<14} {line.get('description') or ''}"
                  f"  (qty {line.get('quantity')})")
        for ln in (ln for ln in canonicalize(doc, t) if ln.merged):
            print(f"      merged automatically: lines {list(ln.indices)} "
                  f"(reference {ln.reference})")

    if not comparison_path.is_file():
        return
    comparison = json.loads(comparison_path.read_text(encoding="utf-8"))
    ambiguities = comparison.get("ambiguities") or []
    if ambiguities:
        print("\nAmbiguities to settle:")
        for a in ambiguities:
            print(f"  {a['pair']}: PO \"{a['reference']}\": {a['reason']}")
            for c in a["candidates"]:
                print(f"      candidate {c['source_lines']} "
                      f"{c.get('reference') or '-'}  {c.get('description') or ''}")
    extra = [p for p in comparison.get("products") or []
             if p.get("status") == "extra"]
    if extra:
        print("\nExtra:")
        for p in extra:
            for t, line in p["lines"].items():
                print(f"  {t} lines {line['source_lines']}: "
                      f"{p.get('reference') or '-'}  {p.get('description') or ''}")


def revise_folder(folder: Path, revisions: dict | None) -> int:
    """Replay L8 with the operator's revisions, then rewrite comparison.json and
    the report. Without revisions, only show the lines and their indexes."""
    validated, _ = load_documents(folder)
    if len(validated) < 2:
        print(f"{folder.name}: {len(validated)} document(s), nothing to compare")
        return 1

    if revisions is None:
        inspect_folder(folder, validated)
        return 0

    gate = SemanticGate.load() if config.SEMANTIC_VETO else None
    try:
        result = comparison_to_dict(
            compare_analysis(validated, gate, overrides=revisions))
    except OverrideError as exc:
        print(f"revision refused: {exc}")
        return 1

    out = folder / "comparison.json"
    _write_json(out, result)
    t = result["totals"]
    print(f"{folder.name}: {t['matches']}/{t['products']} match, "
          f"{t['mismatches']} mismatch(es), {t['ambiguous']} ambiguous  -> {out}")
    summary = refresh_report(folder, result)
    if summary and summary["report"]:
        print(f"  report updated: {summary['report']}")
    elif summary:
        print(f"  ! report not updated: {summary['report_error']}")
    return 0


def refresh_report(folder: Path, comparison: dict) -> dict | None:
    """Update summary.json and the report after a new comparison. Returns the new
    summary, or None if the folder has none. A failed rendering is recorded in the
    summary and loses nothing."""
    summary_path = folder / "summary.json"
    if not summary_path.is_file():
        return None
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    summary["comparison"] = comparison["totals"]
    try:
        report_path = generate_report(summary, comparison, folder / "report.pdf")
        summary["report"] = config.portable(report_path)
        summary.pop("report_error", None)
    except Exception as exc:
        summary["report"], summary["report_error"] = None, str(exc)
    _write_json(summary_path, summary)
    return summary
