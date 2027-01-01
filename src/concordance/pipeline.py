"""Pipeline L0 -> L9 on one PDF that holds several documents.

`process_pdf` runs the stages (see `concordance.stages`, then `validation`,
`comparison`, `reporting`, `db`) and keeps every intermediate result in
`data/outputs/<pdf name>/`. The extraction by the model is the only step that
costs money and can vary; everything after it can be replayed for free from
these files (see `concordance.replay`).
"""

import json
import os
from pathlib import Path

from concordance import config
from concordance.comparison import SemanticGate, compare_analysis, comparison_to_dict
from concordance.db import save_analysis
from concordance.reporting import generate_report
from concordance.stages.classification import classify_page
from concordance.stages.detection import is_native
from concordance.stages.extraction import extract_document
from concordance.stages.grouping import group_pages, validate_scope
from concordance.stages.ingestion import ingest
from concordance.stages.normalization import normalize_document
from concordance.stages.preprocessing import preprocess
from concordance.validation import report_to_dict, validate_document


def make_client():
    """Gemini client, built from GEMINI_API_KEY."""
    from google import genai
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise config.MissingConfigError(
            "Set GEMINI_API_KEY in .env or in the environment "
            "(key: https://aistudio.google.com/apikey)")
    return genai.Client(api_key=api_key)


def load_schemas() -> dict[str, dict]:
    """JSON extraction schema of each document type, ready for L5."""
    schemas = {}
    for doc_type, path in config.SCHEMAS.items():
        schema = json.loads(path.read_text(encoding="utf-8"))
        schema.pop("$schema", None)
        schemas[doc_type] = schema
    return schemas


def _save(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                    encoding="utf-8")


def process_pdf(client, pdf_path: Path, schemas: dict[str, dict],
                progress=None, user_id: int | None = None,
                persist: bool = True) -> dict:
    """Process one PDF and return its summary.

    `progress`: callable(step: int 1..5, detail: str), optional. Steps: 1 reading,
    2 identification, 3 extraction, 4 validation, 5 comparison. The web
    application uses it, the command line does not.

    `persist`: save the analysis in the database (L9). Without it the pipeline
    needs no database and only writes the files of data/outputs/."""
    notify = progress or (lambda n, d: None)
    out = config.OUTPUTS_DIR / pdf_path.stem
    notify(1, "Splitting and rendering the pages…")
    pages = ingest(pdf_path, out / "pages", config.RENDER_DPI)

    detection = []
    for p in pages:
        native = is_native(p["chars"], config.TEXT_THRESHOLD)
        image = Path(p["image"])   # absolute here; only the JSON file is relative
        if not native:
            processed = image.with_name(image.stem + "_proc.png")
            preprocess(image, processed)
            image = processed
        detection.append({"page": p["page"], "scanned": not native,
                          "chars": p["chars"],
                          "image": config.portable(image)})
    _save(out / "detection.json", detection)
    scan_count = sum(1 for d in detection if d["scanned"])
    notify(2, f"{len(pages)} page(s) rendered"
              + (f" · {scan_count} scan(s) cleaned" if scan_count else ""))

    classification = []
    for d in detection:
        notify(2, f"Identifying page {d['page']}…")
        result = classify_page(client, config.MODEL, config.ROOT / d["image"])
        classification.append({"page": d["page"], "type": result.get("type"),
                               "confidence": result.get("confidence")})
    _save(out / "classification.json", classification)

    groups = group_pages([c["type"] for c in classification])
    errors = validate_scope(groups)
    _save(out / "grouping.json", {"groups": groups, "errors": errors})

    documents = []
    doc_details = []
    validated = {}
    scanned_by_page = {d["page"]: d["scanned"] for d in detection}
    if errors:
        status = "out_of_scope"
    else:
        status = "ok"
        image_by_page = {d["page"]: d["image"] for d in detection}
        for i, g in enumerate(groups):
            imgs = [config.ROOT / image_by_page[pg] for pg in g["pages"]]
            notify(3, f"Reading the {g['type']} ({len(imgs)} page(s))…")
            data = extract_document(client, config.MODEL, imgs, schemas[g["type"]])
            base = out / "documents" / f"doc_{i + 1:02d}_{g['type']}"
            _save(base.with_suffix(".json"), data)

            notify(4, f"Checking the arithmetic of the {g['type']}…")
            report = validate_document(normalize_document(data), g["type"])
            report_dict = report_to_dict(report)
            _save(Path(str(base) + "_validation.json"), report_dict)

            validated[g["type"]] = report.corrected_document
            doc_details.append({
                "type": g["type"],
                "is_scanned": any(scanned_by_page[pg] for pg in g["pages"]),
                "raw_extraction": data,
                "validation": report_dict,
            })
            corrected = report_dict["corrected_document"] or {}
            documents.append({
                "document": config.portable(base.with_suffix(".json")),
                "type": g["type"],
                "verdict": report.verdict,
                "confidence": report.confidence,
                "components": report.components,
                # Needed by the amounts table of the report, which reads only the
                # summary and the comparison, never the database.
                "currency": corrected.get("currency"),
                "totals": corrected.get("totals"),
            })

    comparison = None
    if len(validated) >= 2:
        notify(5, "Matching the lines…")
        gate = SemanticGate.load() if config.SEMANTIC_VETO else None
        comparison = comparison_to_dict(compare_analysis(validated, gate))
        _save(out / "comparison.json", comparison)

    summary = {"pdf": config.portable(pdf_path), "pages": len(pages), "status": status,
               "groups": groups, "errors": errors, "documents": documents,
               "comparison": None if comparison is None else comparison["totals"]}

    # The summary is saved before the report: at this point everything that cost a
    # model call is on disk. The report can be generated again with
    # `concordance report`, so its failure must not lose anything.
    _save(out / "summary.json", summary)

    if comparison is not None:
        try:
            report_path = generate_report(summary, comparison, out / "report.pdf")
            summary["report"] = config.portable(report_path)
        except Exception as exc:
            summary["report"] = None
            summary["report_error"] = str(exc)
        _save(out / "summary.json", summary)

    # L9: one transaction for the whole analysis.
    if persist:
        if status == "out_of_scope":
            db_status = "out_of_scope"
        elif comparison["ambiguities"] or any(d["verdict"] == "review" for d in documents):
            db_status = "needs_review"
        else:
            db_status = "completed"
        summary["analysis_id"] = save_analysis(summary, doc_details, comparison,
                                               db_status, user_id)
    return summary
