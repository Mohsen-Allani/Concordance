"""PDF report: HTML and CSS rendered by WeasyPrint.

The report shows comparison.json and summary.json and calculates nothing new: a
difference between the report and these files would be a display bug.

The template receives a context already formatted (build_context), so the HTML holds no
business logic.
"""

import os
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from concordance import config

_TEMPLATES = Path(__file__).parent / "templates"

# Displayed labels and CSS class of the internal values.
_STATUSES = {
    "match": ("Match", "ok"),
    "mismatch": ("Mismatch", "err"),
    "missing": ("Missing", "err"),
    "extra": ("Extra", "err"),
    "ambiguous": ("To review", "warn"),
    "not_comparable": ("Not compared", "mut"),
}
_VERDICTS = {"ok": "Valid", "corrected": "Corrected", "review": "To review"}
_FIELDS = {
    "quantity": "Quantity",
    "unitPrice": "Unit price",
    "discountRate": "Discount (%)",
    "amount": "Amount",
}
_NATURES = {"UNDER_DELIVERY": "under-delivery", "OVER_DELIVERY": "over-delivery"}
_CHECKS = {"ok": ("OK", "ok"), "warning": ("Warning", "warn")}
_ABSENCES = {"DN": "Not delivered", "Invoice": "Not invoiced"}
_DOCUMENT_ORDER = ("PO", "DN", "Invoice")

_TOTALS = (
    ("subtotal", "Subtotal", "money"),
    ("totalDiscount", "Discount", "money"),
    ("netSubtotal", "Net subtotal", "money"),
    ("vatRate", "VAT rate (%)", "rate"),
    ("vatAmount", "VAT", "money"),
    ("stampDuty", "Stamp duty", "money"),
    ("totalInclTax", "Total incl. tax", "money"),
    ("amountDue", "Amount due", "money"),
)


# ------------------------------------------------------------------ formatting

def _status(key):
    label, css = _STATUSES[key]
    return {"key": key, "label": label, "css": css}


def _decimal(v):
    if v is None or str(v).strip() == "":
        return None
    try:
        return Decimal(str(v))
    except InvalidOperation:
        return None


def _number(v):
    """Quantity or rate without useless decimals: 4.000 -> 4."""
    if v is None:
        return None
    s = str(v)
    return s.rstrip("0").rstrip(".") if "." in s else s


def _money(v):
    """Amount with three decimals, as used for the Tunisian dinar."""
    d = _decimal(v)
    return None if d is None else f"{d:.3f}"


def _signed(v, fmt=_money):
    return ("+" if v > 0 else "−") + fmt(abs(v))


def _pair_label(pair):
    return pair.replace("↔", " ↔ ")


def _line(line):
    """One line of a document, as shown in the tables."""
    if not line:
        return None
    return {"reference": line.get("reference") or "—",
            "description": line.get("description") or "—",
            "quantity": _number(line.get("quantity")),
            "unit": line.get("unit"),
            "price": _money(line.get("unitPrice")),
            "discount": _number(line.get("discountRate")),
            "amount": _money(line.get("amount")),
            "merged": bool(line.get("merged"))}


# -------------------------------------------------------------------- sections

def _verdict(comparison):
    if comparison["status"] == "impossible":
        return {"label": "Comparison impossible", "css": "err",
                "detail": comparison["message"]}
    totals = comparison["totals"]
    if n := totals["ambiguous"]:
        return {"label": "Review needed", "css": "warn",
                "detail": f"{n} match{'es' if n > 1 else ''} to settle"}
    if n := totals["mismatches"]:
        return {"label": "Mismatches found", "css": "err",
                "detail": f"{n} of {totals['products']} products"}
    return {"label": "All matching", "css": "ok",
            "detail": f"{totals['products']} products, no mismatch"}


def _documents(summary, comparison, types):
    validated = {d["type"]: d for d in summary.get("documents", [])}
    documents = []
    for t in types:
        meta, doc = comparison["documents"][t], validated.get(t, {})
        documents.append({
            "type": t,
            "number": meta.get("number") or "—",
            "date": meta.get("date") or "—",
            "lines": meta["lines"],
            "verdict": _VERDICTS.get(doc.get("verdict"), "—"),
            "confidence": doc.get("confidence"),
            "totals": doc.get("totals") or {},
            "currency": doc.get("currency"),
        })
    return documents


def _check_total(kind, values):
    """Cross-check of one field of the totals. The PO is the reference when it has the
    field. The tolerance comes from the coarsest printed precision, with a floor of
    0.05% on amounts (same rules as the web page)."""
    present = [(t, _decimal(v)) for t, v in values if _decimal(v) is not None]
    if len(present) < 2:
        return {"label": "Not compared", "css": "mut"}
    reference = next((v for t, v in present if t == "PO"), present[0][1])
    places = min(max(0, -v.as_tuple().exponent) for _, v in present)
    tolerance = Decimal(1).scaleb(-places)
    if kind == "money":
        tolerance = max(tolerance, abs(reference) * Decimal("0.0005"))
    worst = max((v - reference for _, v in present), key=abs)
    if abs(worst) <= tolerance:
        return {"label": "Match", "css": "ok"}
    return {"label": _signed(worst, _number if kind == "rate" else _money), "css": "err"}


def _amounts(documents):
    """Amounts section: one row per field, one column per document, cross-check last."""
    rows = []
    for key, label, kind in _TOTALS:
        values = [(d["type"], d["totals"].get(key)) for d in documents]
        if all(v is None for _, v in values):
            continue
        fmt = _number if kind == "rate" else _money
        rows.append({"label": label, "cells": [fmt(v) for _, v in values],
                     "result": _check_total(kind, values)})
    return rows


def _net_gap(comparison):
    """Net gap between invoiced and ordered on the matched lines: sum of the signed
    amount gaps PO↔Invoice, and the PO amount of the products not invoiced (same
    calculation as the web page)."""
    if "Invoice" not in comparison["documents"]:
        return None
    delta, not_invoiced = Decimal(0), Decimal(0)
    for p in comparison["products"]:
        pair = p["pairs"].get("PO↔Invoice")
        if not pair:
            continue
        if pair["status"] == "missing":
            not_invoiced += _decimal(p["lines"]["PO"]["amount"]) or 0
        for axis in pair.get("axes") or []:
            if axis["field"] == "amount" and axis["status"] == "mismatch":
                delta += _decimal(axis["signed_gap"])
    notes = []
    if delta:
        notes.append("over-invoiced" if delta > 0 else "under-invoiced")
    if not_invoiced:
        notes.append(f"{_money(not_invoiced)} not invoiced")
    return {"delta": _signed(delta) if delta else None,
            "css": "err" if delta else "mut",
            "note": " · ".join(notes)}


def _axes(axes):
    return [{
        "field": _FIELDS[a["field"]],
        "reference": a["reference_value"],
        "compared": a["compared_value"],
        "gap": a.get("signed_gap"),
        "tolerance": a["tolerance"],
        "status": _status(a["status"]),
        "note": _NATURES.get(a.get("nature"), a["reason"]),
    } for a in axes]


def _products(comparison, types):
    """One block per product, one row per document."""
    products = []
    for num, p in enumerate(comparison["products"], start=1):
        absences = {}
        for t in types:
            status = p["pairs"].get(f"PO↔{t}", {}).get("status")
            if p["lines"].get(t):
                continue
            if status == "missing":
                absences[t] = _ABSENCES[t]
            elif status == "ambiguous":
                absences[t] = "To settle"
        products.append({
            "num": num,
            "lines": {t: _line(p["lines"].get(t)) for t in types},
            "absences": absences,
            "pairs": [(_pair_label(pair), _status(p["pairs"][pair]["status"]))
                      for pair in comparison["pairs"] if pair in p["pairs"]],
            "status": _status(p["status"]),
        })
    return products


def _mismatches(comparison):
    """Detail of the pairs with a mismatch. The axes that match are shown too: the gap
    is read in its context."""
    return [{
        "num": num,
        "reference": p["reference"] or "—",
        "description": p["description"] or "—",
        "blocks": [{"pair": _pair_label(pair),
                    "axes": _axes(p["pairs"][pair]["axes"]),
                    "evidence": p["pairs"][pair].get("evidence") or []}
                   for pair in comparison["pairs"]
                   if p["pairs"].get(pair, {}).get("status") == "mismatch"],
    } for num, p in enumerate(comparison["products"], start=1) if p["status"] == "mismatch"]


def _unmatched(comparison, types):
    """Products missing from a document, or absent from the PO."""
    rows = []
    for num, p in enumerate(comparison["products"], start=1):
        if p["status"] not in ("missing", "extra"):
            continue
        present = [t for t in types if t in p["lines"]]
        absent = [t for t in types if t not in p["lines"]]
        rows.append({
            "num": num,
            "type": present[0],
            **_line(p["lines"][present[0]]),
            "status": _status(p["status"]),
            "finding": f"On the {' and '.join(present)}, not on the {' or '.join(absent)}",
        })
    return rows


def _ambiguities(comparison):
    """Both sides of each ambiguity: the disputed line, then its candidates."""
    rows = []
    for a in comparison["ambiguities"]:
        left, right = a["pair"].split("↔")
        rows.append({
            "pair": _pair_label(a["pair"]),
            "reason": a["reason"],
            "lines": [{"source": left, **_line(a["reference_line"])}]
                     + [{"source": f"{right} candidate", **_line(c)} for c in a["candidates"]],
        })
    return rows


def build_context(summary, comparison, generated=None):
    """Context of the template, from the two JSON files of the analysis."""
    generated = generated or datetime.now()
    pairs = comparison.get("pairs", [])
    types = [t for t in _DOCUMENT_ORDER if t in comparison.get("documents", {})]
    documents = _documents(summary, comparison, types)
    return {
        "title": "Comparison report",
        "file": config.original_name(summary.get("pdf", "—")),
        "generated_at": generated.strftime("%d %B %Y, %H:%M"),
        "verdict": _verdict(comparison),
        "types": types,
        "documents": documents,
        "currency": next((d["currency"] for d in documents if d["currency"]), None),
        "summary": [{"pair": _pair_label(pair),
                     "counts": [{**_status(k), "n": n}
                                for k, n in comparison["summary"][pair].items() if n]}
                    for pair in pairs],
        "header": [{"name": c["name"][0].upper() + c["name"][1:], "message": c["message"],
                    "label": _CHECKS[c["status"]][0], "css": _CHECKS[c["status"]][1]}
                   for c in comparison["header"] if c["status"] != "skipped"],
        "amounts": _amounts(documents),
        "net_gap": _net_gap(comparison) if types else None,
        "products": _products(comparison, types),
        "mismatches": _mismatches(comparison),
        "unmatched": _unmatched(comparison, types),
        "ambiguities": _ambiguities(comparison),
    }


# ------------------------------------------------------------------- rendering

def render_html(context):
    # autoescape is explicit: the .j2 extension is not recognised by select_autoescape.
    env = Environment(loader=FileSystemLoader(_TEMPLATES), autoescape=True,
                      trim_blocks=True, lstrip_blocks=True)
    return env.get_template("report.html.j2").render(**context)


_WEASYPRINT = None      # None: not tried yet, False: not available
_ERROR = None


def _weasyprint():
    """Import WeasyPrint only once, whether it works or not.

    Python does not remember failed imports: without this, WeasyPrint would print its
    error banner for every document. The import is late so that the rest of the pipeline
    works without the Pango library.
    """
    global _WEASYPRINT, _ERROR
    if _WEASYPRINT is None:
        dll_dir = config.WEASYPRINT_DLL_DIR
        if dll_dir and Path(dll_dir).is_dir():
            # Must be set before the import: WeasyPrint reads it when it loads.
            os.environ.setdefault("WEASYPRINT_DLL_DIRECTORIES", str(dll_dir))
        try:
            from weasyprint import CSS, HTML
            _WEASYPRINT = (HTML, CSS)
        except Exception as exc:
            _ERROR = next(iter(str(exc).strip().splitlines()), exc.__class__.__name__)
            _WEASYPRINT = False
    return _WEASYPRINT


def generate_report(summary, comparison, out_pdf: Path) -> Path:
    """Render the PDF report. Raises RuntimeError if Pango is not found; the caller
    decides what to do, the extraction being already saved."""
    engine = _weasyprint()
    if engine is False:
        raise RuntimeError(
            f"WeasyPrint is not available: {_ERROR}. Install Pango "
            "(Windows: MSYS2, pacman -S mingw-w64-x86_64-pango) and set "
            "WEASYPRINT_DLL_DIR in .env if it is not found.")
    HTML, CSS = engine

    html = render_html(build_context(summary, comparison))
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html, base_url=str(_TEMPLATES)).write_pdf(
        str(out_pdf), stylesheets=[CSS(str(_TEMPLATES / "report.css"))])
    return out_pdf
