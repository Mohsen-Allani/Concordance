"""Comparison of two lines already matched.

Nothing is calculated again: the values compared are those that L7 validated and,
where needed, rebuilt.

The comparison depends on which fields are present, not on the type of the
document. A field absent on one side makes its axis not comparable, which is not a
mismatch. A DN without prices therefore gives no price mismatch, without any rule
written for the DN.
"""

from decimal import Decimal

from concordance.validation.tolerance import Tolerance, infer_quantum, quantum_of

# Display order, and type of each axis in the result.
AXES = (
    ("quantity", "QUANTITY"),
    ("unitPrice", "PRICE"),
    ("discountRate", "DISCOUNT"),
    ("amount", "AMOUNT"),
)

MATCH = "match"
MISMATCH = "mismatch"
NOT_COMPARABLE = "not_comparable"


def combined_tolerance(*docs):
    """Tolerance shared by several documents, from the coarsest printed precision: a
    document printed to two decimals cannot be judged as finely as one printed to
    three."""
    quanta = [infer_quantum(d) for d in docs if d]
    return Tolerance(max(quanta) if quanta else infer_quantum({}))


def units_conflict(a, b):
    """True only if both units are known and different. A unit absent on one side is
    just missing information."""
    return (a.unit_norm is not None and b.unit_norm is not None
            and a.unit_norm != b.unit_norm)


def _tolerance_for(field, tol, a, b):
    if field == "quantity":
        return Decimal(0)                       # strict equality
    if field == "discountRate":
        return max(quantum_of(a, Decimal("0.01")), quantum_of(b, Decimal("0.01")))
    return tol.terms(2, a)                      # two printed values face to face


def compare_lines(ref, other, tol):
    """One comparison axis per field, in display order."""
    conflict = units_conflict(ref, other)
    axes = []
    for field, axis_type in AXES:
        a, b = getattr(ref, field), getattr(other, field)
        axis = {
            "field": field,
            "type": axis_type,
            "reference_value": a,
            "compared_value": b,
            "gap": None,
            "tolerance": None,
            "status": NOT_COMPARABLE,
            "reason": None,
        }
        axes.append(axis)
        if field == "quantity" and conflict:
            axis["reason"] = f"different units: {ref.unit_norm} / {other.unit_norm}"
            continue
        if a is None or b is None:
            axis["reason"] = "value absent from one of the two documents"
            continue
        limit = _tolerance_for(field, tol, a, b)
        gap = abs(a - b)
        axis["gap"] = gap
        axis["signed_gap"] = b - a          # compared - reference: the sign is the direction
        axis["tolerance"] = limit
        axis["status"] = MATCH if gap <= limit else MISMATCH
        # Receiving less than ordered is a partial delivery, which is common;
        # receiving more is more serious. Same status, but the nature separates them.
        if field == "quantity" and axis["status"] == MISMATCH:
            axis["nature"] = "OVER_DELIVERY" if b > a else "UNDER_DELIVERY"
    return axes


def line_status(axes):
    """Overall status of a pair of lines."""
    statuses = {a["status"] for a in axes}
    return next((s for s in (MISMATCH, MATCH) if s in statuses), NOT_COMPARABLE)
