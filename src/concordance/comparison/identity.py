"""Header checks between documents.

None of them blocks the comparison. The uploaded PDF gathers documents supposed to
belong to the same purchase: these checks confirm it, or say that it may be wrong,
without ever stopping the process.

A check runs only if the information is present on both sides. An absent
cross-reference is the usual case, not a problem.
"""

from decimal import Decimal

from .canonical import normalize_description, normalize_identifier
from .matching import similarity

NAME_THRESHOLD = Decimal("0.75")    # below it, two company names are judged different

EXPECTED_ORDER = ("PO", "DN", "Invoice")


def _check(name, status, message):
    return {"name": name, "status": status, "message": message}


def _party(role, a, b, type_a, type_b):
    """Compare two parties: by tax identifier if both sides have one, by company name
    otherwise."""
    check_name = f"{role} on {type_a} and {type_b}"
    pa, pb = (a.get(role) or {}), (b.get(role) or {})
    tax_a = normalize_identifier(pa.get("taxId"))
    tax_b = normalize_identifier(pb.get("taxId"))
    if tax_a and tax_b:
        if tax_a == tax_b:
            return _check(check_name, "ok", f"same tax identifier ({pa.get('taxId')})")
        return _check(check_name, "warning",
                      f"different tax identifiers: {pa.get('taxId')} / {pb.get('taxId')}")

    name_a, name_b = pa.get("name"), pb.get("name")
    if not name_a or not name_b:
        return _check(check_name, "skipped", f"{role} absent from at least one document")
    score = similarity(normalize_description(name_a), normalize_description(name_b))
    if score >= NAME_THRESHOLD:
        return _check(check_name, "ok", f"company names agree ({score})")
    return _check(check_name, "warning",
                  f"different company names: \"{name_a}\" / \"{name_b}\"")


def _cross_reference(docs, source, target, field):
    """Number of `target` quoted by `source`, checked against the real one."""
    name = f"{target} number on {source}"
    quoted = (docs[source].get("linkedReferences") or {}).get(field)
    actual = docs[target].get("number")
    if not normalize_identifier(quoted) or not normalize_identifier(actual):
        return _check(name, "skipped", "number not present on both sides")
    if normalize_identifier(quoted) == normalize_identifier(actual):
        return _check(name, "ok", f"{source} quotes {actual}")
    return _check(name, "warning",
                  f"{source} quotes {quoted} but the {target} is {actual}")


def _dates(docs):
    """A DN cannot come before its PO, nor an invoice before its DN."""
    checks = []
    dated = [(t, docs[t]["date"]) for t in EXPECTED_ORDER
             if t in docs and docs[t].get("date")]
    for (type_a, date_a), (type_b, date_b) in zip(dated, dated[1:]):
        name = f"dates of {type_a} and {type_b}"
        if date_b < date_a:
            checks.append(_check(name, "warning",
                                 f"wrong order: {type_b} ({date_b}) before {type_a} ({date_a})"))
        else:
            checks.append(_check(name, "ok", f"{type_a} ({date_a}) then {type_b} ({date_b})"))
    return checks


def check_identity(docs):
    """List of header checks. `docs`: {type -> validated document}."""
    checks = []
    types = [t for t in EXPECTED_ORDER if t in docs]
    for type_a, type_b in zip(types, types[1:]):
        for role in ("supplier", "customer"):
            checks.append(_party(role, docs[type_a], docs[type_b], type_a, type_b))

    for source, target, field in (("DN", "PO", "poNumber"),
                                  ("Invoice", "PO", "poNumber"),
                                  ("Invoice", "DN", "dnNumber")):
        if source in docs and target in docs:
            checks.append(_cross_reference(docs, source, target, field))

    checks.extend(_dates(docs))
    return checks
