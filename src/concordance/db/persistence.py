"""Writing an analysis to the database (L9).

One transaction per analysis: everything is saved, or nothing. The `fill_*`
functions copy the result of the pipeline into the tables; the first save and the
human review use the same ones.
"""

from datetime import date
from decimal import Decimal, InvalidOperation

from .models import Analysis, Document, ProductLine, Report, Result
from .session import new_session


def to_decimal(v):
    """Validated documents carry Decimals written as text."""
    if v is None or isinstance(v, Decimal):
        return v
    try:
        return Decimal(str(v))
    except InvalidOperation:
        return None


def to_date(v):
    """Validated documents carry ISO dates written as text."""
    if v is None or hasattr(v, "isoformat"):
        return v
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        return None


def fill_document(doc: Document, validation: dict, originals: dict | None = None) -> None:
    """Fields and lines of a document, from its validation report (L7).

    `originals`: {line index -> {field -> value before correction}}."""
    corrected = validation.get("corrected_document") or {}
    originals = originals or {}
    doc.validation = validation
    doc.verdict = validation.get("verdict")
    doc.confidence = validation.get("confidence")
    doc.number = corrected.get("number")
    doc.document_date = to_date(corrected.get("date"))
    doc.supplier = (corrected.get("supplier") or {}).get("name")
    doc.customer = (corrected.get("customer") or {}).get("name")
    doc.currency = corrected.get("currency")
    doc.lines = [
        ProductLine(
            position=i + 1,
            reference=line.get("reference"),
            description=line.get("description"),
            unit=line.get("unit"),
            quantity=to_decimal(line.get("quantity")),
            unit_price=to_decimal(line.get("unitPrice")),
            discount_rate=to_decimal(line.get("discountRate")),
            amount=to_decimal(line.get("amount")),
            corrected=i in originals,
            original_values=originals.get(i),
        )
        for i, line in enumerate(corrected.get("lines") or [])
    ]


def fill_comparison(analysis: Analysis, comparison: dict | None) -> None:
    """Comparison (L8) and its products, and the lowest confidence score."""
    analysis.comparison = comparison
    analysis.results = [
        Result(
            product_key=p["key"],
            reference=p["reference"],
            description=p["description"],
            status=p["status"],
            pairs=p["pairs"],
        )
        for p in (comparison or {}).get("products", [])
    ]
    scores = [d.confidence for d in analysis.documents if d.confidence is not None]
    if scores:
        analysis.confidence = min(scores)


def fill_report(analysis: Analysis, file_path: str | None) -> None:
    """Path and counts of the PDF report, if there is one."""
    if not file_path:
        return
    totals = (analysis.comparison or {}).get("totals") or {}
    if analysis.report is None:
        analysis.report = Report()
    analysis.report.file_path = file_path
    analysis.report.match_count = totals.get("matches")
    analysis.report.mismatch_count = totals.get("mismatches")
    analysis.report.ambiguous_count = totals.get("ambiguous")


def save_analysis(summary: dict, doc_details: list[dict],
                  comparison: dict | None, status: str,
                  user_id: int | None = None) -> int:
    """Save the analysis and return its id.

    summary      dict returned by process_pdf
    doc_details  for each document: type, is_scanned, raw_extraction (L5),
                 validation (report of L7)
    comparison   full output of L8, or None
    user_id      author of the analysis, None from the command line
    """
    with new_session() as session, session.begin():
        analysis = Analysis(
            file_name=summary["pdf"],
            status=status,
            user_id=user_id,
            page_count=summary.get("pages"),
            errors=summary.get("errors") or None,
        )
        for d in doc_details:
            doc = Document(document_type=d["type"], is_scanned=d.get("is_scanned"),
                           raw_extraction=d.get("raw_extraction"))
            fill_document(doc, d.get("validation") or {})
            analysis.documents.append(doc)
        fill_comparison(analysis, comparison)
        fill_report(analysis, summary.get("report"))

        session.add(analysis)
        session.flush()
        return analysis.analysis_id
