"""Revisions of the operator. Each test locks one gesture of the review screen."""

from decimal import Decimal

import pytest

from concordance.comparison.engine import compare_analysis
from concordance.comparison.overrides import OverrideError


def doc(*lines):
    return {"lines": [dict(line) for line in lines]}


def _pair(result, key, pair):
    product = next(p for p in result["products"] if p["key"] == key)
    return product, product["pairs"].get(pair)


def _quantity_status(pair):
    return next(a["status"] for a in pair["axes"] if a["field"] == "quantity")


SCREWS_PO = doc({"reference": "V1", "description": "STEEL SCREW M8"},
                {"reference": "V2", "description": "STEEL SCREW M8 LONG"})
SCREWS_DN = doc({"description": "STEEL SCREW M8 STANDARD", "quantity": Decimal(10)},
                {"description": "STEEL SCREW M8 LG", "quantity": Decimal(5)})


def test_settle_an_ambiguity():
    """Two screws almost identical: ambiguous without a revision. Once one pair is
    decided, the other line finds its match alone."""
    before = compare_analysis({"PO": SCREWS_PO, "DN": SCREWS_DN})
    assert before["ambiguities"], "the case must be ambiguous without a revision"

    after = compare_analysis({"PO": SCREWS_PO, "DN": SCREWS_DN},
                             overrides={"PO↔DN": {"assignments": {"0": [0]}}})
    assert not after["ambiguities"], after["ambiguities"]
    assert _pair(after, "PO:0", "PO↔DN")[1]["evidence"] == ["settled by the operator"]
    assert _pair(after, "PO:1", "PO↔DN")[1]["status"] != "missing"


def test_move_a_line_to_another_product():
    """The references match, but the operator sees that the invoice swapped the codes:
    the decision comes first, and the matching is replayed around it."""
    po = doc({"reference": "R1", "description": "COPPER TUBE 12", "quantity": Decimal(4)},
             {"reference": "R2", "description": "COPPER TUBE 14", "quantity": Decimal(6)})
    invoice = doc({"reference": "R1", "description": "COPPER TUBE 14", "quantity": Decimal(6)},
                  {"reference": "R2", "description": "COPPER TUBE 12", "quantity": Decimal(4)})

    after = compare_analysis({"PO": po, "Invoice": invoice},
                             overrides={"PO↔Invoice": {"assignments": {"0": [1], "1": [0]}}})
    product, pair = _pair(after, "PO:0", "PO↔Invoice")
    assert product["lines"]["Invoice"]["source_lines"] == [1]
    assert _quantity_status(pair) == "match", pair


def test_merge_two_lines_into_one_ordered_line():
    """An order of 100 delivered in two parts (60 + 40): each one alone would be a
    mismatch, together they match."""
    po = doc({"reference": "A100", "description": "CABLE 3G2.5", "quantity": Decimal(100),
              "unitPrice": Decimal(2), "amount": Decimal(200)})
    dn = doc({"reference": "A100", "description": "CABLE 3G2.5 BATCH 1", "quantity": Decimal(60)},
             {"description": "FLEXIBLE CABLE BATCH 2", "quantity": Decimal(40)})

    after = compare_analysis({"PO": po, "DN": dn},
                             overrides={"PO↔DN": {"assignments": {"0": [0, 1]}}})
    product, pair = _pair(after, "PO:0", "PO↔DN")
    delivered = product["lines"]["DN"]
    assert delivered["merged"] is True
    assert sorted(delivered["source_lines"]) == [0, 1]
    assert delivered["quantity"] == Decimal(100)
    assert _quantity_status(pair) == "match", pair
    assert after["totals"]["mismatches"] == 0


def test_detach_a_line():
    """A line matched by mistake: once detached it becomes extra, and the product is
    missing again. Two exact findings instead of a false mismatch."""
    po = doc({"reference": "K7", "description": "O-RING 25MM", "quantity": Decimal(10)})
    dn = doc({"reference": "K7", "description": "FLAT GASKET 25MM", "quantity": Decimal(10)})

    after = compare_analysis({"PO": po, "DN": dn}, overrides={"PO↔DN": {"detached": [0]}})
    assert _pair(after, "PO:0", "PO↔DN")[1]["status"] == "missing"
    extra = next(p for p in after["products"] if p["key"].startswith("EXTRA"))
    assert extra["status"] == "extra"
    assert extra["pairs"]["PO↔DN"]["detached"] is True


def test_detached_line_is_never_a_candidate():
    po = doc({"reference": "V1", "description": "STEEL SCREW M8"})
    dn = doc({"description": "STEEL SCREW M8 STANDARD", "quantity": Decimal(10)},
             {"description": "STEEL SCREW M8 SPECIAL", "quantity": Decimal(10)})
    assert compare_analysis({"PO": po, "DN": dn})["ambiguities"]

    after = compare_analysis({"PO": po, "DN": dn}, overrides={"PO↔DN": {"detached": [1]}})
    assert not after["ambiguities"], after["ambiguities"]
    assert _pair(after, "PO:0", "PO↔DN")[1]["status"] in ("match", "mismatch", "not_comparable")


def test_same_revisions_give_the_same_result():
    overrides = {"PO↔DN": {"assignments": {"0": [0]}}}
    documents = {"PO": SCREWS_PO, "DN": SCREWS_DN}
    assert (compare_analysis(documents, overrides=overrides)
            == compare_analysis(documents, overrides=overrides))


@pytest.mark.parametrize("overrides, message", [
    ({"PO↔DN": {"assignments": {"0": [0], "1": [0]}}}, "assigned to two different PO lines"),
    ({"PO↔DN": {"assignments": {"0": [0]}, "detached": [0]}}, "both assigned and detached"),
    ({"PO↔DN": {"assignments": {"9": [0]}}}, "does not exist"),
    ({"PO↔DN": {"assignments": {"0": [9]}}}, "does not exist"),
    ({"PO↔DN": {"assignments": {"0": []}}}, "non-empty list"),
    ({"DN↔Invoice": {"assignments": {"0": [0]}}}, "cannot be revised"),
])
def test_conflicts_are_refused_with_a_message(overrides, message):
    with pytest.raises(OverrideError, match=message):
        compare_analysis({"PO": SCREWS_PO, "DN": SCREWS_DN}, overrides=overrides)


def test_merge_on_a_line_already_merged():
    """Two lines with the same reference are merged automatically. Either of their
    original indexes means the whole merged line."""
    po = doc({"reference": "A100", "description": "CABLE", "quantity": Decimal(100)})
    dn = doc({"reference": "A100", "description": "CABLE L1", "quantity": Decimal(30)},
             {"reference": "A100", "description": "CABLE L2", "quantity": Decimal(30)},
             {"description": "CABLE REST", "quantity": Decimal(40)})

    after = compare_analysis({"PO": po, "DN": dn},
                             overrides={"PO↔DN": {"assignments": {"0": [1, 2]}}})
    product, pair = _pair(after, "PO:0", "PO↔DN")
    assert sorted(product["lines"]["DN"]["source_lines"]) == [0, 1, 2]
    assert product["lines"]["DN"]["quantity"] == Decimal(100)
    assert _quantity_status(pair) == "match", pair
