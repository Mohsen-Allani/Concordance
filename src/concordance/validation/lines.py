"""Check of each line.

Relation checked: quantity x unitPrice x (1 - discountRate) = amount.
When no discount is printed but all the lines are below the gross product, an implicit
discount is deduced, provided that the lines agree with each other. The agreement is
judged with the rounding uncertainty of each line, not with a fixed threshold.
"""

from dataclasses import dataclass, field
from decimal import Decimal

from .report import Check
from .tolerance import q3, ratio


@dataclass
class LineSums:
    gross: Decimal = None          # Σ quantity x unit price (None if unknown)
    net: Decimal = None            # Σ amount (None if unknown)
    quantity: Decimal = Decimal(0)  # Σ |quantity|, to carry the rounding of prices
    count: int = 0                 # number of lines
    checked: int = 0               # lines whose relation could be tested
    unreconciled: int = 0          # lines tested and wrong
    ratios: list = field(default_factory=list)
    filled: Decimal = Decimal(0)   # share of the cells that are filled


def _median(xs):
    s = sorted(xs)
    n = len(s)
    if not n:
        return None
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def _rel_change(old, new, floor):
    scale = max(abs(old), abs(new), floor)
    return abs(new - old) / scale


def consensus_discount(lines, tol):
    """Implicit discount rate shared by the lines, or None if they disagree.

    Returns (rate, observations, spread); each observation is
    (index, implied rate, uncertainty of that rate)."""
    implied = []
    for i, ln in enumerate(lines, 1):
        q, price, amount = ln.get("quantity"), ln.get("unitPrice"), ln.get("amount")
        if ln.get("discountRate") is not None or None in (q, price, amount):
            continue
        gross = q * price
        if gross <= 0:
            continue
        pct = (gross - amount) / gross * 100
        slack = tol.scaled(q, gross) / gross * 100
        implied.append((i, pct, slack))

    if not implied:
        return None, [], None

    pcts = [p for _, p, _ in implied]
    spread = max(pcts) - min(pcts)
    if all(abs(p) <= u for _, p, u in implied):
        return Decimal(0), implied, spread
    median = _median(pcts)
    if all(abs(p - median) <= u for _, p, u in implied):
        return median, implied, spread
    return None, implied, spread


def reconcile_lines(lines, rate, tol, monetary=True):
    """Test each line and suggest the cheapest correction.

    The correction suggested is the one that needs the smallest RELATIVE change of the
    value read, without assuming which field is wrong."""
    checks = []
    sums = LineSums(count=len(lines))
    gross_sum, net_sum = Decimal(0), Decimal(0)
    gross_ok = net_ok = True
    cells, cells_filled = 0, 0

    for i, ln in enumerate(lines, 1):
        q, price, amount = ln.get("quantity"), ln.get("unitPrice"), ln.get("amount")
        discount = ln.get("discountRate")

        for f in ("description", "quantity"):
            cells += 1
            cells_filled += 1 if ln.get(f) not in (None, "", []) else 0
        if ln.get("reference") or ln.get("embeddedReferences"):
            cells_filled += 1
        cells += 1

        if q is None or price is None:
            gross_ok = False
        else:
            gross_sum += q * price
            sums.quantity += abs(q)
        if amount is None:
            net_ok = False
        else:
            net_sum += amount

        if None in (q, price, amount):
            missing = [f for f, v in (("quantity", q), ("unitPrice", price),
                                      ("amount", amount)) if v is None]
            if monetary or q is None:
                checks.append(Check(f"line {i}", "warning",
                                    f"cannot be checked, missing field(s): {', '.join(missing)}"))
            continue

        gross = q * price
        applied = discount if discount is not None else (rate if rate is not None else Decimal(0))
        expected = gross * (1 - applied / 100)
        allowed = tol.scaled(q, gross)
        if applied:
            allowed += tol.rate_slack(gross, discount if discount is not None else applied)

        r = ratio(expected, amount, allowed)
        sums.checked += 1
        sums.ratios.append(r)
        if r is not None and r <= 1:
            continue

        floor = tol.quantum
        cands = []
        if gross > 0:
            cands.append(("amount", expected, _rel_change(amount, expected, floor)))
        factor = 1 - applied / 100
        if price and factor:
            v = amount / (price * factor)
            cands.append(("quantity", v, _rel_change(q, v, Decimal(1))))
        if q and factor:
            v = amount / (q * factor)
            cands.append(("unitPrice", v, _rel_change(price, v, floor)))

        if cands:
            cands.sort(key=lambda c: c[2])
            fld, val, cost = cands[0]
            checks.append(Check(
                f"line {i}", "warning",
                f"{q} x {price} - {q3(applied)}% = {q3(expected)} ≠ {amount} "
                f"(gap {q3(r)}x the tolerance); cheapest correction "
                f"{fld} = {q3(val)} ({q3(cost * 100)}% of the value read)"))
        else:
            checks.append(Check(f"line {i}", "error",
                                f"inconsistent and cannot be rebuilt ({q} x {price} ≠ {amount})"))
        sums.unreconciled += 1

    sums.gross = gross_sum if gross_ok else None
    sums.net = net_sum if net_ok else None
    sums.filled = Decimal(cells_filled) / cells if cells else Decimal(0)
    return checks, sums
