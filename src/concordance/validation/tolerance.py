"""Tolerances.

No tolerance is a fixed amount of money. Each accepted gap comes from (1) the printed
precision really seen in the document and (2) the size of the values compared. A
document printed to three decimals and one printed to whole units do not get the same
tolerance, and a line of 12,000 is not judged with the same margin as a line of 12.
"""

from collections import Counter
from decimal import Decimal

REL_FLOOR = Decimal("0.0005")     # relative share, absorbs the scale on large amounts
MATERIAL_REL = Decimal("0.01")    # gap judged "material" (1% of the document's size)
MIN_QUANTUM = Decimal("0.001")
MAX_QUANTUM = Decimal("0.01")
DEFAULT_QUANTUM = Decimal("0.01")

_MONEY_LINE = ("unitPrice", "amount")
_MONEY_TOTAL = ("subtotal", "totalDiscount", "netSubtotal", "vatAmount",
                "stampDuty", "totalInclTax", "amountDue")


def decimals(value):
    """Number of decimals really printed (kept by Decimal(str))."""
    if not isinstance(value, Decimal):
        return None
    exp = value.as_tuple().exponent
    if not isinstance(exp, int):
        return None
    return -exp if exp < 0 else 0


def quantum_of(value, default=DEFAULT_QUANTUM):
    """Printed step of a single value (e.g. 5.25 -> 0.01)."""
    d = decimals(value)
    return default if d is None else Decimal(1).scaleb(-d)


def infer_quantum(doc):
    """Printed step of the document: the most frequent number of decimals among its
    amounts."""
    counts = Counter()
    for line in doc.get("lines") or []:
        for f in _MONEY_LINE:
            d = decimals(line.get(f))
            if d:
                counts[d] += 1
    totals = doc.get("totals") or {}
    for f in _MONEY_TOTAL:
        d = decimals(totals.get(f))
        if d:
            counts[d] += 1
    if not counts:
        return DEFAULT_QUANTUM
    best = max(counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
    return max(MIN_QUANTUM, min(MAX_QUANTUM, Decimal(1).scaleb(-best)))


class Tolerance:
    """Turns an arithmetic relation into the largest gap accepted."""

    def __init__(self, quantum=DEFAULT_QUANTUM, rel=REL_FLOOR):
        self.quantum = quantum
        self.half = quantum / 2
        self.rel = rel

    @classmethod
    def infer(cls, doc):
        return cls(infer_quantum(doc))

    def terms(self, count, reference):
        """`count` rounded values take part in the relation. Each may be off by half a
        step; a relative floor is added."""
        ref = abs(reference) if reference is not None else Decimal(0)
        return max(Decimal(count), Decimal(1)) * self.half + self.rel * ref

    def sum_of(self, n, reference):
        """n printed values added up, against a printed total."""
        return self.terms(n + 1, reference)

    def scaled(self, factor, reference):
        """A printed unit value multiplied by `factor` (the rounding of the unit price
        is multiplied by the quantity), against a printed value."""
        return self.terms(abs(factor) + 1, reference)

    def rate_slack(self, base, rate):
        """Margin for the rounding of a printed rate (5% may be 5.4%)."""
        if base is None or rate is None:
            return Decimal(0)
        return abs(base) * quantum_of(rate, Decimal(1)) / 200

    def material(self, scale):
        """Gap beyond which two competing reconstructions really differ, and not just
        by rounding."""
        return max(self.quantum, MATERIAL_REL * abs(scale or 0))


def close(a, b, tol):
    if a is None or b is None:
        return None
    return abs(a - b) <= tol


def ratio(a, b, tol):
    """Gap in multiples of the tolerance: up to 1 is fine, 3 is three times too far.
    The score is built on this relative value."""
    if a is None or b is None or not tol:
        return None
    return abs(a - b) / tol


def quality(r):
    """Ratio -> mark between 0 and 1, decreasing smoothly beyond the tolerance."""
    if r is None:
        return None
    excess = r - 1
    if excess <= 0:
        return Decimal(1)
    return Decimal(1) / (Decimal(1) + excess)


def q3(x):
    """Value rounded to three decimals, for display."""
    return None if x is None else Decimal(str(x)).quantize(Decimal("0.001"))
