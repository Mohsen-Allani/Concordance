"""Matching of the lines (L8). Each test locks a design decision, not a detail of the
code."""

from decimal import Decimal

from concordance.comparison.canonical import canonicalize, strip_label
from concordance.comparison.engine import compare_analysis
from concordance.comparison.fields import combined_tolerance, compare_lines
from concordance.comparison.matching import match


def doc(*lines):
    return {"lines": [dict(line) for line in lines]}


def lines(doc_type, *raw):
    return canonicalize(doc(*raw), doc_type)


def test_codes_win_over_text():
    """Two padlocks with the same description on the PO: only the codes decide."""
    po = lines("PO",
               {"reference": "P1", "description": "PADLOK BLOCUS BRASS 60MM",
                "embeddedReferences": ["REF 2110160"]},
               {"reference": "P2", "description": "PADLOK BLOCUS BRASS 60MM",
                "embeddedReferences": ["ref 77600"]})
    invoice = lines("Invoice",
                    {"reference": "2110160", "description": "PADLOCK BRASS 60 MM"},
                    {"reference": "77600", "description": "PADLOCK BRASS 60MM"})
    r = match(po, invoice)
    assert r.pairs[0][0] == 0 and r.pairs[1][0] == 1, r.pairs
    assert not r.ambiguous


def test_label_before_a_code_is_removed():
    assert strip_label("REF 2110160") == "2110160"
    assert strip_label("n° 4684008") == "4684008"
    assert strip_label("REFA123") == "REFA123"     # nothing proves that REF is a label


def test_common_code_is_a_weak_proof():
    """"8.8" on two lines of each side must not give a strong link."""
    po = lines("PO",
               {"reference": "A", "description": "HEX BOLT GALV CL 8.8 M",
                "embeddedReferences": ["12*40"]},
               {"reference": "B", "description": "HEX BOLT GALV 8.8 M",
                "embeddedReferences": ["10*40"]})
    invoice = lines("Invoice",
                    {"reference": "X", "description": "HEX BOLT GALV M12*40 DIN 933 CL. 8.8"},
                    {"reference": "Y", "description": "HEX BOLT GALV M10*40 DIN 933 CL. 8.8"})
    r = match(po, invoice)
    assert r.pairs[0][0] == 0 and r.pairs[1][0] == 1, r.pairs


DRILL_BITS = lines("PO",
                   {"reference": "R1", "description": "GROUND STEEL DRILL BIT 5MM"},
                   {"reference": "R2", "description": "GROUND STEEL DRILL BIT 5MM"})
DRILL_BIT = lines("Invoice", {"reference": "Z9", "description": "GROUND STEEL DRILL BIT 5 MM"})


def test_ambiguity_does_not_use_up_the_candidates():
    """Two PO lines want the same candidate: both are reported, and the candidate is
    neither given to one of them nor counted as extra."""
    r = match(DRILL_BITS, DRILL_BIT)
    assert not r.pairs
    assert len(r.ambiguous) == 2
    assert r.target_only == []          # waiting for a review, not unmatched


def test_operator_decision():
    r = match(DRILL_BITS, DRILL_BIT, resolutions={0: 0})
    assert r.pairs[0][0] == 0
    assert r.pairs[0][2] == ["settled by the operator"]
    assert r.reference_only == [1]      # the other one is now really missing
    assert not r.ambiguous


def test_order_of_the_lines_does_not_matter():
    a = {"reference": "A", "description": "RIVET POP", "embeddedReferences": ["4.8*16"]}
    b = {"reference": "B", "description": "RIVET POP", "embeddedReferences": ["4*12.7"]}
    invoice = lines("Invoice",
                    {"reference": "X", "description": "ALUMINIUM RIVET 4.8X16 MM"},
                    {"reference": "Y", "description": "ALUMINIUM RIVET 4X12.7 MM"})
    r1 = match(lines("PO", a, b), invoice)
    r2 = match(lines("PO", b, a), invoice)
    assert r1.pairs[0][0] == 0 and r1.pairs[1][0] == 1
    assert r2.pairs[0][0] == 1 and r2.pairs[1][0] == 0


def test_direction_of_a_quantity_gap():
    def delivered(doc_type, quantity):
        return lines(doc_type, {"reference": "R", "description": "BOLT",
                                "quantity": Decimal(quantity)})[0]

    ordered, tol = delivered("PO", 100), combined_tolerance({}, {})
    axis = compare_lines(ordered, delivered("DN", 60), tol)[0]
    assert axis["status"] == "mismatch" and axis["nature"] == "UNDER_DELIVERY"
    assert axis["signed_gap"] == Decimal(-40)
    axis = compare_lines(ordered, delivered("DN", 130), tol)[0]
    assert axis["nature"] == "OVER_DELIVERY" and axis["signed_gap"] == Decimal(30)


def test_ambiguous_products_in_the_result():
    r = compare_analysis({
        "PO": doc({"reference": "R1", "description": "DRILL BIT 5MM"},
                  {"reference": "R2", "description": "DRILL BIT 5MM"}),
        "Invoice": doc({"reference": "Z9", "description": "DRILL BIT 5 MM"}),
    })
    assert [p["status"] for p in r["products"]] == ["ambiguous", "ambiguous"]
    assert r["totals"]["ambiguous"] == 2


def test_line_absent_from_the_po_is_reported_once():
    """Delivered and invoiced, never ordered: one extra product, not two."""
    extra = {"reference": "GL-9", "description": "SAFETY GLOVES SIZE 9", "quantity": Decimal(10)}
    bolt = {"reference": "B1", "description": "BOLT", "quantity": Decimal(5)}
    r = compare_analysis({"PO": doc(bolt), "DN": doc(bolt, extra), "Invoice": doc(bolt, extra)})
    extras = [p for p in r["products"] if p["status"] == "extra"]
    assert [p["key"] for p in extras] == ["EXTRA:DN:0"]
    assert extras[0]["pairs"]["DN↔Invoice"]["status"] == "match"
