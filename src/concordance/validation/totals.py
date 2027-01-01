"""Solver of the totals block.

Five fields are linked by accounting equalities. Each field gets candidate values: the
one that was read, plus those that the equations give from the others. Every
combination is evaluated. The best one satisfies the most relations while changing the
original reading the least, "the least" being measured as a share of the document's
size and not in money.

Ambiguity is kept for a real doubt: a competing reconstruction counts only if it equals
the best one on the three ranking criteria, and only the fields absent from the
document can differ. A field that was really read is direct proof: no combination can
question it.
"""

from dataclasses import dataclass, field
from decimal import Decimal
from itertools import product

from .tolerance import q3, quality, ratio

CORE = ("subtotal", "netSubtotal", "totalDiscount", "vatRate", "vatAmount")

QUALITY_MARGIN = Decimal("0.02")    # below it, two reconstructions are equally good
COST_MARGIN = Decimal("0.05")       # below it, two reconstructions cost the same


@dataclass
class SolverResult:
    best: dict = field(default_factory=dict)
    read: dict = field(default_factory=dict)
    satisfied: int = 0
    applicable: int = 0
    quality: Decimal = Decimal(0)
    edit_cost: Decimal = Decimal(0)     # share of the document's size that was changed
    ambiguous: bool = False
    alternatives: list = field(default_factory=list)
    scale: Decimal = Decimal(0)
    reconstructed: tuple = ()           # fields absent from the document, so guessed


def document_scale(totals, sums):
    """Size of the document: the scale of everything that is relative."""
    values = [sums.gross, sums.net, totals.get("subtotal"), totals.get("netSubtotal"),
              totals.get("totalInclTax")]
    values = [abs(v) for v in values if v is not None]
    return max(values) if values else Decimal(0)


def _candidates(read, sums, rate):
    """Plausible values of each field: the reading and every possible deduction."""
    subtotal, net, discount, vat_rate, vat = (read[k] for k in CORE)
    cand = {k: [] for k in CORE}

    def add(k, v):
        if v is None:
            return
        v = q3(v)
        if v >= 0 and v not in cand[k]:
            cand[k].append(v)

    for k in CORE:
        add(k, read[k])

    add("subtotal", sums.gross)
    if None not in (net, discount):
        add("subtotal", net + discount)

    add("netSubtotal", sums.net)
    if None not in (subtotal, discount):
        add("netSubtotal", subtotal - discount)
    if vat_rate not in (None, 0) and vat is not None:
        add("netSubtotal", vat / (vat_rate / 100))

    add("totalDiscount", Decimal(0))
    if None not in (subtotal, net):
        add("totalDiscount", subtotal - net)
    if None not in (sums.gross, sums.net):
        add("totalDiscount", sums.gross - sums.net)
    if None not in (rate, sums.gross):
        add("totalDiscount", sums.gross * rate / 100)

    if net not in (None, 0) and vat is not None:
        add("vatRate", vat / net * 100)
    if sums.net not in (None, 0) and vat is not None:
        add("vatRate", vat / sums.net * 100)

    if None not in (net, vat_rate):
        add("vatAmount", net * vat_rate / 100)
    if None not in (sums.net, vat_rate):
        add("vatAmount", sums.net * vat_rate / 100)

    for k in CORE:
        if not cand[k]:
            cand[k] = [read[k]]
    return cand


def _score(values, sums, rate, tol):
    """Number of relations satisfied and average quality."""
    satisfied = applicable = 0
    total_quality = Decimal(0)

    def test(lhs, rhs, allowed):
        nonlocal satisfied, applicable, total_quality
        if lhs is None or rhs is None:
            return
        applicable += 1
        r = ratio(lhs, rhs, allowed)
        total_quality += quality(r)
        if r <= 1:
            satisfied += 1

    subtotal, net, discount, vat_rate, vat = (values[k] for k in CORE)

    if sums.gross is not None:
        test(subtotal, sums.gross, tol.terms(sums.quantity + 1, subtotal))
    if sums.net is not None:
        test(net, sums.net, tol.sum_of(sums.count, net))
    if None not in (subtotal, discount):
        test(subtotal - discount, net, tol.terms(3, net))
    if None not in (net, vat_rate):
        test(net * vat_rate / 100, vat,
             tol.terms(vat_rate / 100 + 1, vat) + tol.rate_slack(net, vat_rate))
    if None not in (rate, sums.gross):
        test(discount, sums.gross * rate / 100,
             tol.terms(sums.quantity + 1, discount) + tol.rate_slack(sums.gross, rate))

    mean = total_quality / applicable if applicable else Decimal(0)
    return satisfied, applicable, mean


def _edit_cost(assignment, read, scale, tol):
    """Cost of a reconstruction: sum of the gaps with the reading, as a share of the
    document's size."""
    cost = sum((abs(assignment[k] - read[k]) for k in CORE
                if k != "vatRate" and None not in (read[k], assignment[k])), Decimal(0))
    return cost / (scale or tol.quantum)


def reconcile_totals(totals, sums, rate, tol):
    """Rebuild the totals block and report a material ambiguity."""
    read = {k: totals.get(k) for k in CORE}
    scale = document_scale(totals, sums)
    cand = _candidates(read, sums, rate)

    scored = []
    for combo in product(*(cand[k] for k in CORE)):
        values = dict(zip(CORE, combo))
        satisfied, applicable, mean = _score(values, sums, rate, tol)
        cost = _edit_cost(values, read, scale, tol)
        scored.append((satisfied, mean, -cost, values, applicable))

    scored.sort(key=lambda t: t[:3], reverse=True)
    best_satisfied, best_quality, best_cost, best, applicable = scored[0]

    material = tol.material(scale)
    reconstructed = tuple(k for k in CORE if read[k] is None)

    ambiguous, alternatives = False, []
    for satisfied, mean, cost, values, _ in scored[1:]:
        if satisfied < best_satisfied:
            break
        if best_quality - mean > QUALITY_MARGIN or best_cost - cost > COST_MARGIN:
            continue
        diverging = {k: (best[k], values[k]) for k in reconstructed
                     if None not in (best[k], values[k])
                     and abs(best[k] - values[k]) > material}
        if not diverging:
            continue
        ambiguous = True
        if len(alternatives) < 3:
            alternatives.append({
                "assignment": {k: str(v) for k, v in values.items() if v is not None},
                "relations_satisfied": satisfied,
                "quality": str(q3(mean)),
                "relative_cost": str(q3(-cost)),
                "diverging_fields": {k: [str(a), str(b)] for k, (a, b) in diverging.items()},
            })

    return SolverResult(best=best, read=read, satisfied=best_satisfied, applicable=applicable,
                        quality=best_quality, edit_cost=-best_cost, ambiguous=ambiguous,
                        alternatives=alternatives, scale=scale, reconstructed=reconstructed)
