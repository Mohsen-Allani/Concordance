"""Validation of one document (L7).

Tolerance -> implicit discount -> check of the lines -> reconstruction of the totals ->
corrected document -> certification -> score. No step decides alone: the verdict comes
from the certification and the structural problems, the score measures the quality.
"""

import copy

from .certification import certify_document
from .lines import consensus_discount, reconcile_lines
from .report import Check, ValidationReport
from .scoring import confidence
from .tolerance import Tolerance, close, q3
from .totals import CORE, reconcile_totals


def _discount_check(rate, implied, spread):
    if rate == 0:
        return Check("line discounts", "ok", "no implicit discount")
    if rate is not None:
        return Check("line discounts", "recovered",
                     f"unprinted discount ≈ {q3(rate)}% on {len(implied)} line(s)")
    return Check("line discounts", "warning",
                 f"implicit discounts disagree (spread of {q3(spread)} points)")


def _apply_solver(solver, corrected, checks, recovered, suggestions, tol):
    for k in CORE:
        read, best = solver.read[k], solver.best[k]
        if best is None:
            continue
        corrected["totals"][k] = best
        if read is None:
            if best:
                recovered[k] = best
                checks.append(Check(f"totals.{k}", "recovered", f"absent → rebuilt as {best}"))
        elif not close(best, read, tol.material(solver.scale)):
            suggestions[k] = best
            checks.append(Check(f"totals.{k}", "warning",
                                f"read {read}, consistent value {best}"))
        else:
            checks.append(Check(f"totals.{k}", "ok", f"{read}"))

    if solver.ambiguous:
        detail = ", ".join(f"{k}: {a} or {b}" for k, (a, b)
                           in solver.alternatives[0]["diverging_fields"].items())
        checks.append(Check("solver", "warning",
                            f"{len(solver.alternatives)} competing reconstruction(s) "
                            f"on fields absent from the document: {detail}"))


def _spread_discount(rate, corrected, solver, sums, tol):
    """Write the implicit discount on the lines that do not print it.

    The agreement of the lines is enough: consensus_discount returns a rate only if
    EVERY measurable line implies the same one, within its rounding. The confirmation by
    the totals, when there are some, is recorded for information."""
    for line in corrected["lines"]:
        if line.get("discountRate") is None and None not in (
                line.get("quantity"), line.get("unitPrice")):
            line["discountRate"] = q3(rate)

    if solver is None or sums.gross is None:
        return None
    expected = sums.gross * (1 - rate / 100)
    if close(solver.best["netSubtotal"], expected, tol.terms(sums.quantity + 1, expected)):
        return Check("discount ↔ totals", "confirmed",
                     f"discount of {q3(rate)}% confirmed by the rebuilt netSubtotal")
    return Check("discount ↔ totals", "warning",
                 f"discount of {q3(rate)}% deduced from the lines but not confirmed "
                 f"by the totals")


def _certification_check(certificate):
    if not certificate["applicable"]:
        return Check("certification", "ok", "no amount in this document, nothing to certify")
    if certificate["certified"]:
        return Check("certification", "ok",
                     f"whole chain checked ({certificate['relations_ok']} relations)")
    return Check("certification", "error" if certificate["relations_failed"] else "warning",
                 f"chain not certified: {certificate['relations_failed']} failed, "
                 f"{certificate['relations_skipped']} relation(s) skipped")


def validate_document(doc, doc_type):
    """Validate a normalised document (L6) and return a ValidationReport."""
    checks, recovered, suggestions = [], {}, {}
    lines = doc.get("lines") or []
    totals = doc.get("totals") or {}
    tol = Tolerance.infer(doc)

    rate, implied, spread = consensus_discount(lines, tol)
    if implied:
        checks.append(_discount_check(rate, implied, spread))

    monetary = bool(totals) or any(
        line.get("unitPrice") is not None or line.get("amount") is not None
        for line in lines)
    line_checks, sums = reconcile_lines(lines, rate, tol, monetary)
    checks.extend(line_checks)

    corrected = copy.deepcopy(doc)
    solver = None
    if totals and (sums.gross is not None or sums.net is not None):
        solver = reconcile_totals(totals, sums, rate, tol)
        _apply_solver(solver, corrected, checks, recovered, suggestions, tol)

    if rate:
        recovered["discountRate"] = q3(rate)
        check = _spread_discount(rate, corrected, solver, sums, tol)
        if check:
            checks.append(check)

    if not doc.get("number"):
        checks.append(Check("number", "error", "document number missing"))
    if not (doc.get("supplier") or {}).get("name"):
        checks.append(Check("supplier", "warning", "supplier name missing"))
    if not lines:
        checks.append(Check("lines", "error", "no line extracted"))

    certificate = certify_document(corrected, tol)
    checks.append(_certification_check(certificate))

    score, components = confidence(corrected, doc_type, sums, certificate, solver)

    has_error = any(c.status == "error" for c in checks) or sums.unreconciled > 0
    not_certified = certificate["applicable"] and not certificate["certified"]
    # An ambiguity blocks only if the arithmetic does not settle it.
    blocking_ambiguity = (solver is not None and solver.ambiguous
                          and not certificate["certified"])
    if has_error or not_certified or blocking_ambiguity:
        verdict = "review"
    elif suggestions:
        verdict = "corrected"
    else:
        verdict = "ok"

    solver_detail = {} if solver is None else {
        "relations_satisfied": solver.satisfied,
        "relations_applicable": solver.applicable,
        "quality": str(q3(solver.quality)),
        "relative_edit_cost": str(q3(solver.edit_cost)),
        "material_threshold": str(q3(tol.material(solver.scale))),
        "rebuilt_fields": list(solver.reconstructed),
        "ambiguous": solver.ambiguous,
        "blocking_ambiguity": blocking_ambiguity,
        "alternatives": solver.alternatives,
    }

    return ValidationReport(verdict=verdict, confidence=score, components=components,
                            checks=checks, recovered=recovered, suggestions=suggestions,
                            corrected_document=corrected, certificate=certificate,
                            solver=solver_detail)
