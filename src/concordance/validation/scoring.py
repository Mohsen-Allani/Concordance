"""Confidence score.

The model does not grade itself: the score is rebuilt entirely from facts that can be
measured. Four components, all between 0 and 1 and all relative:

  lines         average quality of the line relations (gap against its tolerance)
  totals        average quality of the relations of the totals block
  completeness  share of the expected information really extracted
  stability     1 - share of the document's size that the solver had to correct

A component that does not apply (a DN has no totals) is left out and its weight is
shared between the others, rather than counted as a failure.
"""

from decimal import Decimal

WEIGHTS = {
    "lines": Decimal("0.35"),
    "totals": Decimal("0.30"),
    "completeness": Decimal("0.20"),
    "stability": Decimal("0.15"),
}

AMBIGUITY_PENALTY = Decimal("0.15")   # remaining doubt of the solver: lowers the score

_COMMON = ["number", "date", "supplier.name", "customer.name", "lines"]
_BY_TYPE = {
    "PO": ["totals.subtotal|totals.netSubtotal"],
    "DN": [],
    "Invoice": ["totals.subtotal|totals.netSubtotal", "totals.totalInclTax|totals.amountDue"],
}


def _get(doc, path):
    cur = doc
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def _present(doc, spec):
    return any(_get(doc, p) not in (None, "", [], {}) for p in spec.split("|"))


def completeness(doc, doc_type, sums):
    """Share of the expected information really present, in the header and the lines."""
    specs = _COMMON + _BY_TYPE[doc_type]
    header = Decimal(sum(1 for s in specs if _present(doc, s))) / len(specs)
    if sums.count == 0:
        return header
    return header * Decimal("0.6") + sums.filled * Decimal("0.4")


def _mean(values):
    values = [v for v in values if v is not None]
    if not values:
        return None
    return sum(values) / len(values)


def confidence(doc, doc_type, sums, certificate, solver):
    """Returns (score, components). The components stay in the report, so the score can
    be explained."""
    components = {
        "lines": _mean(certificate["line_scores"]),
        "totals": _mean(certificate["total_scores"]),
        "completeness": completeness(doc, doc_type, sums),
        "stability": (max(Decimal(0), Decimal(1) - min(Decimal(1), solver.edit_cost))
                      if solver is not None else None),
    }

    usable = {k: v for k, v in components.items() if v is not None}
    total_weight = sum(WEIGHTS[k] for k in usable)
    score = sum(WEIGHTS[k] * v for k, v in usable.items()) / total_weight
    score = max(Decimal(0), min(Decimal(1), score))

    detail = {k: float(round(v, 3)) for k, v in usable.items()}
    detail["weights"] = {k: float(WEIGHTS[k] / total_weight) for k in usable}

    if solver is not None and solver.ambiguous:
        score = max(Decimal(0), score - AMBIGUITY_PENALTY)
        detail["ambiguity_penalty"] = float(AMBIGUITY_PENALTY)

    return float(round(score, 3)), detail
