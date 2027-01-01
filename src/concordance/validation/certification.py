"""Certification: arithmetic proof of the whole corrected document.

Each relation is recorded with its tolerance and its gap, so it can be read and checked
afterwards. Two kinds of relations:
  - blocking: the document is not certified if one fails;
  - informative: they may fail for a good reason (the amount due differs from the total
    including tax after a deposit, a retention or a rounding).
"""

from collections import Counter
from decimal import Decimal

from .tolerance import q3, quality, ratio


def _link(links, name, lhs, rhs, allowed, blocking=True):
    if lhs is None or rhs is None:
        links.append({"relation": name, "status": "skipped",
                      "reason": "missing value", "blocking": blocking})
        return
    r = ratio(lhs, rhs, allowed)
    ok = r is not None and r <= 1
    links.append({"relation": name, "status": "ok" if ok else "failed",
                  "left": str(q3(lhs)), "right": str(q3(rhs)),
                  "gap": str(q3(abs(lhs - rhs))), "tolerance": str(q3(allowed)),
                  "ratio": str(q3(r)), "blocking": blocking})


def stamp_convention(net, vat, stamp, total, due):
    """The stamp duty is sometimes included in the total including tax, sometimes added
    only to the amount due. Nothing is assumed: the convention kept is the one that best
    closes the two relations of the document.

    Returns (label, share of the stamp in the total, share in the amount due)."""
    if not stamp:
        return "no stamp duty", Decimal(0), Decimal(0)

    options = []
    for label, share in (("stamp duty included in totalInclTax", stamp),
                         ("stamp duty added after totalInclTax", Decimal(0))):
        gap = Decimal(0)
        if None not in (net, vat, total):
            gap += abs(net + vat + share - total)
        if None not in (total, due):
            gap += abs(total + (stamp - share) - due)
        options.append((gap, label, share))
    options.sort(key=lambda o: o[0])
    _, label, share = options[0]
    return label, share, stamp - share


def certify_document(doc, tol):
    """Check every relation on the corrected document.

    Returns a certificate with the relations, their gaps and the marks used by the
    confidence score."""
    lines = doc.get("lines") or []
    totals = doc.get("totals") or {}
    links = []

    gross_sum = net_sum = Decimal(0)
    quantity = Decimal(0)
    have_gross = have_net = True
    n_net = 0

    for i, ln in enumerate(lines, 1):
        q, price, amount = ln.get("quantity"), ln.get("unitPrice"), ln.get("amount")
        discount = ln.get("discountRate") or Decimal(0)
        if None in (q, price):
            have_gross = False
        else:
            gross_sum += q * price
            quantity += abs(q)
        if amount is None:
            have_net = False
        else:
            net_sum += amount
            n_net += 1
        if None not in (q, price, amount):
            gross = q * price
            allowed = tol.scaled(q, gross)
            if discount:
                allowed += tol.rate_slack(gross, discount)
            _link(links, f"line {i}: {q} x {price} x (1 - {discount}%) = amount",
                  gross * (1 - discount / 100), amount, allowed)

    subtotal, net = totals.get("subtotal"), totals.get("netSubtotal")
    discount, vat_rate = totals.get("totalDiscount"), totals.get("vatRate")
    vat = totals.get("vatAmount")
    stamp, total = totals.get("stampDuty"), totals.get("totalInclTax")
    due = totals.get("amountDue")

    if have_gross:
        _link(links, "Σ (quantity x unitPrice) = subtotal", gross_sum, subtotal,
              tol.terms(quantity + 1, subtotal))
    if have_net:
        _link(links, "Σ amount = netSubtotal", net_sum, net, tol.sum_of(n_net, net))
    if None not in (subtotal, discount):
        _link(links, "subtotal - totalDiscount = netSubtotal", subtotal - discount, net,
              tol.terms(3, net))
    if None not in (net, vat_rate):
        _link(links, f"netSubtotal x {vat_rate}% = vatAmount", net * vat_rate / 100, vat,
              tol.terms(vat_rate / 100 + 1, vat) + tol.rate_slack(net, vat_rate))

    convention, in_total, in_due = stamp_convention(net, vat, stamp, total, due)
    if None not in (net, vat):
        _link(links, "netSubtotal + VAT + stamp duty = totalInclTax" if in_total
              else "netSubtotal + VAT = totalInclTax",
              net + vat + in_total, total, tol.terms(4, total))
    if None not in (total, due):
        _link(links, ("totalInclTax + stamp duty = amountDue" if in_due
                      else "totalInclTax = amountDue") + " (informative)",
              total + in_due, due, tol.terms(3, total), blocking=False)

    # Every line relation is blocking, so this list holds lines and totals.
    checked = [link for link in links if link["blocking"] and link["status"] != "skipped"]
    marks = [(link["relation"].startswith("line "), quality(Decimal(link["ratio"])))
             for link in checked]
    statuses = Counter(link["status"] for link in links)

    return {
        "certified": bool(checked) and all(link["status"] == "ok" for link in checked),
        "applicable": bool(checked),
        "stamp_convention": convention,
        "relations_ok": statuses["ok"],
        "relations_failed": statuses["failed"],
        "relations_skipped": statuses["skipped"],
        "line_scores": [mark for is_line, mark in marks if is_line],
        "total_scores": [mark for is_line, mark in marks if not is_line],
        "links": links,
    }
