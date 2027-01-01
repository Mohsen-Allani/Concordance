"""Three-way matching (L8).

Everything is matched on the purchase order, never two target documents with each
other. The link DN <-> Invoice follows: if both point to the same PO line, they
correspond. Three independent matchings could contradict each other (DN3 = PO1,
Invoice2 = PO1 and DN3 != Invoice2) and make the report useless. Going through the PO
makes the contradiction impossible.

A line delivered or invoiced that is not on the PO does not disappear: it is matched
with the other unmatched lines in a last pass, then reported as "extra", once and not
once per document.
"""

from .canonical import canonicalize
from .fields import MATCH, MISMATCH, NOT_COMPARABLE, combined_tolerance, compare_lines, line_status
from .identity import check_identity
from .matching import match
from .overrides import prepare as prepare_overrides

REFERENCE = "PO"
TARGETS = ("DN", "Invoice")

MISSING = "missing"
EXTRA = "extra"
AMBIGUOUS = "ambiguous"

# Status of a product: the most serious one among its pairs.
SEVERITY = (MISMATCH, AMBIGUOUS, MISSING, MATCH, NOT_COMPARABLE)


def _describe(line):
    return {
        "type": line.document_type,
        "source_lines": list(line.indices),
        "merged": line.merged,
        "reference": line.reference,
        "description": line.description,
        "unit": line.unit,
        "quantity": line.quantity,
        "unitPrice": line.unitPrice,
        "discountRate": line.discountRate,
        "amount": line.amount,
    }


def _product(key, *lines):
    """Product seen through the given lines; the first one names it."""
    return {"key": key, "reference": lines[0].reference, "description": lines[0].description,
            "lines": {line.document_type: _describe(line) for line in lines},
            "pairs": {}, "status": None}


def _compared_pair(a, b, tolerance, **details):
    axes = compare_lines(a, b, tolerance)
    return {"status": line_status(axes), **details, "axes": axes}


def _po_products(lines, matchings, tolerances):
    """One product per PO line, compared with the line matched in each target."""
    products = [_product(f"{REFERENCE}:{i}", line) for i, line in enumerate(lines[REFERENCE])]
    for t, matching in matchings.items():
        pair = f"{REFERENCE}↔{t}"
        for i, (j, score, evidence) in sorted(matching.pairs.items()):
            products[i]["lines"][t] = _describe(lines[t][j])
            products[i]["pairs"][pair] = _compared_pair(
                lines[REFERENCE][i], lines[t][j], tolerances[pair],
                match_score=score, evidence=evidence)
        for i in matching.reference_only:
            products[i]["pairs"][pair] = {
                "status": MISSING, "message": f"on the {REFERENCE}, not on the {t}"}
        for a in matching.ambiguous:
            products[a["reference_index"]]["pairs"][pair] = {
                "status": AMBIGUOUS, "reason": a["reason"], "candidates": a["candidates"]}

    # DN <-> Invoice follows from the two matchings on the PO.
    if len(matchings) == 2:
        (a, in_a), (b, in_b) = matchings.items()
        for i, product in enumerate(products):
            if i in in_a.pairs and i in in_b.pairs:
                product["pairs"][f"{a}↔{b}"] = _compared_pair(
                    lines[a][in_a.pairs[i][0]], lines[b][in_b.pairs[i][0]],
                    tolerances[f"{a}↔{b}"],
                    inferred=f"both lines point to the same {REFERENCE} line")
    return products


def _extra_products(lines, matchings, tolerances, exclusions, gate):
    """Target lines absent from the PO, matched with each other when both targets
    have one. Returns (products, ambiguities)."""
    unmatched = {t: [lines[t][j] for j in m.target_only] for t, m in matchings.items()}
    products, ambiguities, used = [], [], set()

    def not_on_po(t):
        return {"status": EXTRA, "message": f"on the {t}, not on the {REFERENCE}"}

    if len(matchings) == 2:
        a, b = matchings
        pair = f"{a}↔{b}"
        rest = match(unmatched[a], unmatched[b], gate)
        ambiguities = [{"pair": pair, **x} for x in rest.ambiguous]
        for i, (j, score, evidence) in sorted(rest.pairs.items()):
            product = _product(f"EXTRA:{a}:{i}", unmatched[a][i], unmatched[b][j])
            product["pairs"] = {
                pair: _compared_pair(unmatched[a][i], unmatched[b][j], tolerances[pair],
                                     match_score=score, evidence=evidence),
                f"{REFERENCE}↔{a}": not_on_po(a),
                f"{REFERENCE}↔{b}": not_on_po(b),
            }
            products.append(product)
            used |= {(a, i), (b, j)}

    for t, matching in matchings.items():
        pair = f"{REFERENCE}↔{t}"
        for k, line in enumerate(unmatched[t]):
            if (t, k) in used:
                continue
            product = _product(f"EXTRA:{t}:{k}", line)
            product["pairs"][pair] = not_on_po(t)
            if matching.target_only[k] in exclusions.get(pair, ()):
                product["pairs"][pair] = {"status": EXTRA, "detached": True,
                                          "message": "detached by the operator"}
            products.append(product)

    for product in products:
        product["status"] = EXTRA
    return products, ambiguities


def _summary(products, ambiguities, pairs):
    """Number of products by status, for each pair of documents."""
    summary = {}
    for pair in pairs:
        counts = dict.fromkeys(
            (MATCH, MISMATCH, MISSING, EXTRA, AMBIGUOUS, NOT_COMPARABLE), 0)
        for product in products:
            if pair in product["pairs"]:
                counts[product["pairs"][pair]["status"]] += 1
        # The ambiguities PO <-> target are already counted through their product.
        if not pair.startswith(REFERENCE):
            counts[AMBIGUOUS] += sum(1 for a in ambiguities if a["pair"] == pair)
        summary[pair] = counts
    return summary


def _impossible(message):
    return {"status": "impossible", "message": message,
            "header": [], "products": [], "summary": {}, "ambiguities": []}


def compare_analysis(documents, gate=None, overrides=None):
    """Compare the documents of one purchase.

    documents  {type -> validated document (corrected_document)}
    gate       semantic veto, optional (see semantic.py)
    overrides  the operator's revisions (see overrides.py). They are constraints, not
               results: the whole matching is replayed with them.

    Returns a dictionary ready to be saved and to feed the report.
    """
    documents = {t: d for t, d in documents.items() if d}
    targets = [t for t in TARGETS if t in documents]
    if REFERENCE not in documents:
        return _impossible("no purchase order: nothing to compare with")
    if not targets:
        return _impossible("no delivery note and no invoice: nothing to compare")

    lines = {t: canonicalize(d, t) for t, d in documents.items()}
    lines, resolutions, exclusions = prepare_overrides(lines, overrides)

    pairs = [f"{REFERENCE}↔{t}" for t in targets]
    if len(targets) == 2:
        pairs.append("↔".join(targets))
    tolerances = {pair: combined_tolerance(*(documents[t] for t in pair.split("↔")))
                  for pair in pairs}

    matchings = {t: match(lines[REFERENCE], lines[t], gate,
                          resolutions.get(f"{REFERENCE}↔{t}"),
                          exclusions.get(f"{REFERENCE}↔{t}"))
                 for t in targets}

    products = _po_products(lines, matchings, tolerances)
    for product in products:
        statuses = {p["status"] for p in product["pairs"].values()}
        product["status"] = next(s for s in SEVERITY if s in statuses)
    extra, extra_ambiguities = _extra_products(lines, matchings, tolerances, exclusions, gate)
    products += extra
    ambiguities = [{"pair": f"{REFERENCE}↔{t}", **a}
                   for t, m in matchings.items() for a in m.ambiguous] + extra_ambiguities

    mismatches = sum(1 for p in products if p["status"] in (MISMATCH, MISSING, EXTRA))
    return {
        "status": "mismatches" if mismatches or ambiguities else "ok",
        "revisions": overrides or None,
        "reference_document": REFERENCE,
        "documents": {t: {"number": d.get("number"), "date": d.get("date"),
                          "lines": len(lines[t])} for t, d in documents.items()},
        "header": check_identity(documents),
        "pairs": pairs,
        "summary": _summary(products, ambiguities, pairs),
        "ambiguities": ambiguities,
        "products": products,
        "totals": {
            "products": len(products),
            "matches": sum(1 for p in products if p["status"] == MATCH),
            "mismatches": mismatches,
            "ambiguous": len(ambiguities),
        },
    }
