"""L4: pages of the same type form one document."""


def group_pages(page_types: list[str]) -> list[dict]:
    """Pages of each type, in order of first appearance."""
    groups: dict[str, list[int]] = {}
    for page_no, page_type in enumerate(page_types, start=1):
        groups.setdefault(page_type, []).append(page_no)
    return [{"type": t, "pages": pages} for t, pages in groups.items()]


def validate_scope(groups: list[dict]) -> list[str]:
    """Reasons why the PDF cannot be compared; empty if it can."""
    counts = {g["type"]: len(g["pages"]) for g in groups}
    errors = []
    if not counts.get("PO"):
        errors.append("no PO page found")
    if counts.get("OTHER"):
        errors.append(f"{counts['OTHER']} page(s) not recognised")
    if not counts.get("DN") and not counts.get("Invoice"):
        errors.append("expected at least 1 DN or 1 Invoice, none found")
    return errors
