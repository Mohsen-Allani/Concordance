"""The operator's revisions, applied to the matching (L8).

Everything done on the review screen comes down to one operation: "line(s) X of the
target document belong to line Y of the PO, or to nothing". Settling an ambiguity,
fixing a match, merging two delivered lines into one ordered line, detaching a line:
four gestures, one structure.

Format (JSON, kept in the database as an audit trail):

    {
      "PO↔DN":      {"assignments": {"0": [2, 4], "3": [1]}, "detached": [5]},
      "PO↔Invoice": {"assignments": {"2": [0]}}
    }

The indexes are those of the original lines of the document (position in
document["lines"]), never the canonical indexes, which move with each merge. An
original line absorbed by an automatic merge (repeated reference) means the whole
canonical line that holds it.

The revisions do not modify the result: they are constraints set before the matching,
which is then replayed in full. Same documents and same revisions give the same result.
"""

from .canonical import merge_lines

EDITABLE_PAIRS = ("PO↔DN", "PO↔Invoice")


class OverrideError(ValueError):
    """Invalid revision; the message is meant for the user."""


def _original_to_canonical(lines):
    """Original index -> canonical index. Several originals can point to the same
    canonical line (automatic merge on the reference)."""
    return {original: i for i, line in enumerate(lines) for original in line.indices}


def _index(value, mapping, pair, name):
    """Canonical index of an original line, or an explicit error."""
    try:
        value = int(value)
    except (TypeError, ValueError):
        raise OverrideError(f"{pair}: invalid {name} index \"{value}\"") from None
    if value not in mapping:
        raise OverrideError(f"{pair}: {name} line {value} does not exist")
    return mapping[value]


def _read_spec(pair, spec, ref_map, target_map):
    """Revision of one pair, checked and translated to canonical indexes."""
    target_type = pair.split("↔")[1]
    assignments = {}
    for po_line, targets in (spec.get("assignments") or {}).items():
        po = _index(po_line, ref_map, pair, "PO")
        if not isinstance(targets, (list, tuple)) or not targets:
            raise OverrideError(
                f"{pair}: the assignment of PO line {po_line} must be a "
                f"non-empty list of indexes")
        if po in assignments:
            raise OverrideError(
                f"{pair}: PO line {po_line} has two assignments "
                f"(original lines merged on the same reference?)")
        assignments[po] = sorted({_index(j, target_map, pair, target_type) for j in targets})

    detached = {_index(j, target_map, pair, target_type)
                for j in spec.get("detached") or []}

    # One target line cannot belong to two PO lines, nor be assigned and detached at
    # the same time: the conflict is reported, never settled here.
    seen = set()
    for group in assignments.values():
        for j in group:
            if j in seen:
                raise OverrideError(
                    f"{pair}: {target_type} line {j} is assigned to two different PO lines")
            if j in detached:
                raise OverrideError(
                    f"{pair}: {target_type} line {j} is both assigned and detached")
            seen.add(j)

    return assignments, detached


def _merge_groups(lines, assignments):
    """Merge the lines assigned together. Returns the new list and the table old ->
    new canonical index. Each merged line takes the place of its first member."""
    groups = {min(g): g for g in assignments.values() if len(g) > 1}
    absorbed = {j: head for head, g in groups.items() for j in g if j != head}

    rebuilt, remap = [], {}
    for i, line in enumerate(lines):
        if i in absorbed:
            continue
        rebuilt.append(merge_lines([lines[j] for j in groups[i]]) if i in groups else line)
        remap[i] = len(rebuilt) - 1
    for j, head in absorbed.items():
        remap[j] = remap[head]
    return rebuilt, remap


def prepare(lines, overrides):
    """Apply the revisions to the canonical lines.

    lines      {type -> [CanonicalLine]} from canonicalize()
    overrides  structure documented at the top of the module, or None

    Returns (lines, resolutions, exclusions):
      lines        target lists, merged again where needed
      resolutions  {pair -> {canonical PO index -> canonical target index}}
      exclusions   {pair -> set of detached canonical target indexes}
    """
    resolutions, exclusions = {}, {}
    unknown = set(overrides or {}) - set(EDITABLE_PAIRS)
    if unknown:
        raise OverrideError(
            f"pairs that cannot be revised: {', '.join(sorted(unknown))}; "
            f"only {' and '.join(EDITABLE_PAIRS)} can")

    lines = dict(lines)
    for pair in EDITABLE_PAIRS:
        spec = (overrides or {}).get(pair)
        if not spec:
            continue
        target = pair.split("↔")[1]
        if target not in lines:
            raise OverrideError(f"{pair}: no {target} document in this analysis")

        assignments, detached = _read_spec(pair, spec, _original_to_canonical(lines["PO"]),
                                           _original_to_canonical(lines[target]))
        lines[target], remap = _merge_groups(lines[target], assignments)
        resolutions[pair] = {po: remap[group[0]] for po, group in assignments.items()}
        exclusions[pair] = {remap[j] for j in detached}

    return lines, resolutions, exclusions
