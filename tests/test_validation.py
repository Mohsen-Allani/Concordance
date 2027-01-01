"""Arithmetic validation (L7): solver, implicit discount, certification, score."""

import copy
from decimal import Decimal

from concordance.stages.normalization import normalize_document
from concordance.validation import validate_document
from concordance.validation.tolerance import Tolerance, infer_quantum, quality, ratio

from .data import NATIVE_EXTRACTIONS, SCENARIO_PO, line


def validate(raw, doc_type="PO"):
    return validate_document(normalize_document(copy.deepcopy(raw)), doc_type)


def statuses(report):
    return {c.name: c.status for c in report.checks}


def test_consistent_document_is_certified():
    r = validate(NATIVE_EXTRACTIONS["PurchaseOrderExtract"])
    assert r.verdict == "ok"
    assert r.certificate["certified"] is True
    assert r.certificate["relations_failed"] == 0
    assert r.confidence > 0.9


def test_po_of_the_scenario_is_valid():
    r = validate(SCENARIO_PO)
    assert r.verdict == "ok" and r.certificate["certified"]


def test_inconsistent_line_is_reported_with_a_correction():
    raw = copy.deepcopy(SCENARIO_PO)
    raw["lines"][1]["amount"] = "385,600"            # 24 x 11.900 = 285.600
    r = validate(raw)
    assert r.verdict == "review"
    assert statuses(r)["line 2"] == "warning"
    assert "amount = 285.600" in next(c.message for c in r.checks if c.name == "line 2")


def test_wrong_subtotal_is_detected():
    raw = copy.deepcopy(SCENARIO_PO)
    raw["totals"].update(subtotal="500,000", netSubtotal="500,000")
    r = validate(raw)
    assert r.verdict in ("review", "corrected")
    assert r.certificate["relations_failed"] >= 1 or r.suggestions


def test_missing_total_is_rebuilt():
    raw = copy.deepcopy(SCENARIO_PO)
    raw["totals"]["subtotal"] = None
    assert validate(raw).recovered.get("subtotal") == Decimal("432.400")


def test_implicit_discount_is_found_and_written_on_the_lines():
    """Three lines with 10% off and no discount column: their agreement is enough to
    deduce the rate."""
    raw = {"number": "R1", "date": "01/01/2026",
           "supplier": {"name": "S"}, "customer": {"name": "C"}, "currency": "TND",
           "lines": [line("A", "ITEM A", "10", "100,000", "900,000"),
                     line("B", "ITEM B", "5", "40,000", "180,000"),
                     line("C", "ITEM C", "2", "50,000", "90,000")],
           "totals": {"subtotal": "1 300,000", "netSubtotal": "1 170,000"}}
    r = validate(raw)
    assert statuses(r)["line discounts"] == "recovered"
    assert r.recovered["discountRate"] == Decimal("10.000")
    assert all(ln["discountRate"] == Decimal("10.000") for ln in r.corrected_document["lines"])


def test_document_without_number_or_lines_needs_a_review():
    r = validate({"number": None, "date": None, "supplier": {"name": None},
                  "customer": {"name": None}, "lines": [], "totals": {}})
    assert r.verdict == "review"
    assert statuses(r)["number"] == "error" and statuses(r)["lines"] == "error"


def test_dn_without_amounts_has_nothing_to_certify():
    r = validate(NATIVE_EXTRACTIONS["DeliveryNoteExtract"], "DN")
    assert r.certificate["applicable"] is False
    assert r.verdict == "ok"


def test_same_document_gives_the_same_result():
    a, b = validate(SCENARIO_PO), validate(SCENARIO_PO)
    assert a.confidence == b.confidence and a.corrected_document == b.corrected_document


def test_the_input_is_not_modified():
    document = normalize_document(SCENARIO_PO)
    before = copy.deepcopy(document)
    validate_document(document, "PO")
    assert document == before


# ------------------------------------------------------------------ tolerances

def test_tolerance_follows_the_printed_precision():
    """No tolerance is a fixed amount: it follows the decimals printed in the document."""
    three = normalize_document({"lines": [{"unitPrice": "0,185"}], "totals": {}})
    two = normalize_document({"lines": [{"unitPrice": "85,50"}], "totals": {}})
    assert infer_quantum(three) == Decimal("0.001")
    assert infer_quantum(two) == Decimal("0.01")
    fine, coarse = Tolerance(Decimal("0.001")), Tolerance(Decimal("0.01"))
    assert fine.terms(2, Decimal(100)) < coarse.terms(2, Decimal(100))


def test_tolerance_grows_with_the_amount():
    tol = Tolerance(Decimal("0.01"))
    assert tol.terms(2, Decimal(120000)) > tol.terms(2, Decimal(12))


def test_ratio_and_quality():
    assert quality(ratio(Decimal(10), Decimal(10), Decimal("0.05"))) == 1
    assert quality(ratio(Decimal(10), Decimal(10.5), Decimal("0.05"))) < Decimal("0.2")
    assert ratio(None, Decimal(1), Decimal(1)) is None
