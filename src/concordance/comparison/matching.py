"""Matching of the lines of two documents.

The problem is not to compare two lines but to know which ones correspond. Three
levels of proof, from the strongest to the weakest:

  1. key      both lines carry the same explicit reference
  2. bridge   a code of one is found in the other; its strength depends on how
              rare it is in the documents, not on its length
  3. text     similarity of the descriptions

Two rules apply everywhere:

  No quantity and no price is used for the matching. These are the very values
  whose mismatches are looked for: matching on them would hide every error.

  In case of a tie, nothing is matched. A wrong match costs more than a missing one:
  it creates a price mismatch between two different products that nobody can explain.

Lines are assigned one by one from the strongest proof down, not by a global optimum:
each match can then be explained by its own proof.
"""

from decimal import Decimal
from difflib import SequenceMatcher

MIN_SIMILARITY = Decimal("0.62")     # below it, a text similarity proves nothing
AMBIGUITY_MARGIN = Decimal("0.05")   # two candidates closer than this are a tie
BRIDGE_LENGTH = 3                    # a shorter fragment identifies nothing
STRONG_BRIDGE_LENGTH = 4             # a code of 3 characters, even unique, stays weak

# The proofs are ranked, not added up. A shared code always wins over similar text:
# two neighbouring items of one supplier have almost the same description, and the
# code is exactly what separates them.
LEVEL_KEY = 3             # same explicit reference
LEVEL_STRONG_BRIDGE = 2   # shared code, unique on each side
LEVEL_WEAK_BRIDGE = 1
LEVEL_TEXT = 0

try:                                                    # faster and finer if installed
    from rapidfuzz.fuzz import token_set_ratio as _rf
except ImportError:                                     # otherwise, no dependency
    _rf = None


def similarity(a, b):
    """Similarity of two normalised descriptions, between 0 and 1."""
    if not a or not b:
        return Decimal(0)
    if _rf is not None:
        return Decimal(str(_rf(a, b) / 100)).quantize(Decimal("0.001"))
    ta, tb = set(a.split()), set(b.split())
    if not ta or not tb:
        return Decimal(0)
    jaccard = Decimal(len(ta & tb)) / Decimal(len(ta | tb))
    ordered = SequenceMatcher(None, " ".join(sorted(ta)), " ".join(sorted(tb))).ratio()
    return max(jaccard, Decimal(str(ordered))).quantize(Decimal("0.001"))


class Rarity:
    """Rarity of a code in a document: number of lines that carry it.

    A code identifies a line only if it is rare. "8.8" on six lines is a property of
    the family, not a proof; "A7X9" on a single line of each side is almost a
    signature. Rarity is measured on the documents of the analysis, so the same code
    can be strong here and weak elsewhere.
    """

    def __init__(self, lines):
        self._lines = lines
        self._cache = {}

    def count(self, token):
        if token not in self._cache:
            self._cache[token] = sum(1 for ln in self._lines if token in ln.haystack)
        return self._cache[token]

    def is_common(self, token):
        """Carried by more than half of the lines. Only for documents of 4 lines or
        more: on a tiny document, "half" means nothing."""
        n = len(self._lines)
        return n >= 4 and self.count(token) > n // 2


def _bridge(a, b):
    """Codes of one line found in the other, searched as substrings of the compact
    description: a prefix or a space must not be enough to miss a bridge."""
    return ({t for t in a.codes if len(t) >= BRIDGE_LENGTH and t in b.haystack}
            | {t for t in b.codes if len(t) >= BRIDGE_LENGTH and t in a.haystack})


def evaluate(a, b, rarity_a, rarity_b, gate=None):
    """Level of proof, score and evidence of a candidate pair.

    Levels are compared first; the score only separates pairs of the same level.

    The semantic veto applies to text similarity only: a shared code is a fact, the
    opinion of a model cannot overturn it.
    """
    evidence = []
    text = similarity(a.description_norm, b.description_norm)

    shared_keys = a.keys & b.keys
    if shared_keys:
        evidence.append(f"same reference: {', '.join(sorted(shared_keys))}")
        return LEVEL_KEY, Decimal(1), evidence

    shared = _bridge(a, b)
    if shared:
        retained = {t for t in shared
                    if not rarity_a.is_common(t) and not rarity_b.is_common(t)}
        ignored = shared - retained
        if ignored:
            evidence.append(f"codes too common, ignored: {', '.join(sorted(ignored))}")
        if retained:
            strong = any(len(t) >= STRONG_BRIDGE_LENGTH
                         and rarity_a.count(t) <= 1 and rarity_b.count(t) <= 1
                         for t in retained)
            detail = ", ".join(f"{t} ({rarity_a.count(t)}×/{rarity_b.count(t)}×)"
                               for t in sorted(retained))
            evidence.append(f"shared code: {detail}")
            if text >= MIN_SIMILARITY:
                evidence.append(f"similar descriptions ({text})")
            level = LEVEL_STRONG_BRIDGE if strong else LEVEL_WEAK_BRIDGE
            return level, max(text, Decimal("0.70")), evidence

    if text >= MIN_SIMILARITY:
        if gate is not None and gate.rejects(a.description, b.description):
            return LEVEL_TEXT, Decimal(0), \
                ["semantic veto: descriptions with a different meaning"]
        evidence.append(f"similar descriptions ({text})")
        return LEVEL_TEXT, text, evidence

    return LEVEL_TEXT, Decimal(0), evidence


class Matching:
    """Result of matching a target document on the reference document."""

    def __init__(self):
        self.pairs = {}             # reference index -> (target index, score, evidence)
        self.ambiguous = []         # cases left to the operator
        self.reference_only = []
        self.target_only = []


def _fields(ln):
    """Fields of a line as shown with an ambiguity: the operator decides on these
    values, so they travel with it."""
    return {"reference": ln.reference, "description": ln.description,
            "quantity": ln.quantity, "unit": ln.unit,
            "unitPrice": ln.unitPrice, "amount": ln.amount}


def _ambiguity(reference, target, i, candidates, reason):
    """Record used by the review screen and the report: the indexes make it possible
    to replay the comparison with the operator's decision, the fields to take it."""
    return {
        "reference_index": i,
        "reference": reference[i].label(),
        "source_lines": list(reference[i].indices),
        "reference_line": _fields(reference[i]),
        "reason": reason,
        "candidates": [{"index": j, "label": target[j].label(),
                        "source_lines": list(target[j].indices),
                        **_fields(target[j])}
                       for j in sorted(candidates)],
    }


def match(reference, target, gate=None, resolutions=None, exclusions=None):
    """Match `target` on `reference`, without ever looking at the numbers.

    `resolutions`: {reference index -> target index}, pairs decided by the operator.
    They come first: the comparison is replayed with these pairs locked.

    `exclusions`: target indexes detached by the operator. Removed before any pass,
    they can neither be matched nor be candidates, and end up unmatched ("extra").

    An ambiguity only concerns the disputed reference line: its candidates stay free,
    since none was ever given to it. Removing them would starve a valid match further
    down and create a false "missing".
    """
    result = Matching()
    exclusions = set(exclusions or ())
    free_ref = set(range(len(reference)))
    free_target = set(range(len(target))) - exclusions
    disputes = {}   # reference index -> reason

    rarity_ref = Rarity(reference)
    rarity_target = Rarity(target)

    def assign(i, j, score, evidence):
        result.pairs[i] = (j, score, evidence)
        free_ref.discard(i)
        free_target.discard(j)

    # --- pass 0: decisions of the operator, locked ------------------------
    for i, j in sorted((resolutions or {}).items()):
        if i in free_ref and j in free_target:
            assign(i, j, Decimal(1), ["settled by the operator"])

    # --- pass 1: exact references, the strongest proof --------------------
    for i in sorted(free_ref):
        candidates = [j for j in sorted(free_target) if reference[i].keys & target[j].keys]
        if not candidates:
            continue
        if len(candidates) > 1:
            disputes[i] = "several lines carry the same reference"
            continue
        j = candidates[0]
        _, score, evidence = evaluate(reference[i], target[j], rarity_ref, rarity_target)
        assign(i, j, score, evidence)
    free_ref -= set(disputes)

    # --- pass 2: bridges and similarity -----------------------------------
    # The grid covers every remaining pair. The disputed lines are in it as rivals,
    # but are never assigned automatically.
    grid = {}
    for i in sorted(free_ref | set(disputes)):
        for j in sorted(free_target):
            level, score, evidence = evaluate(reference[i], target[j],
                                              rarity_ref, rarity_target, gate)
            if score > 0:
                grid[(i, j)] = (level, score, evidence)

    ranking = sorted(grid.items(), key=lambda kv: (-kv[1][0], -kv[1][1], kv[0]))
    for (i, j), (level, score, evidence) in ranking:
        if i not in free_ref or j not in free_target:
            continue
        rivals = any((k == i) != (m == j)
                     and (k in free_ref or k in disputes) and m in free_target
                     and n == level and s > score - AMBIGUITY_MARGIN
                     for (k, m), (n, s, _) in grid.items())
        if rivals:
            disputes[i] = "several candidates too close to choose"
            free_ref.discard(i)
            continue                                    # j stays free
        assign(i, j, score, evidence)

    # --- pass 3: disputes with a single candidate left --------------------
    # Pass 2 may have used all the rivals of a disputed line but one: the dispute is
    # then settled. Each one settled can release another, hence the loop.
    changed = True
    while changed:
        changed = False
        for i in sorted(disputes):
            candidates = [(j, grid[(i, j)]) for j in sorted(free_target) if (i, j) in grid]
            if not candidates:
                continue
            top = max(n for _, (n, _, _) in candidates)
            best = max(s for _, (n, s, _) in candidates if n == top)
            finalists = [j for j, (n, s, _) in candidates
                         if n == top and s > best - AMBIGUITY_MARGIN]
            if len(finalists) != 1:
                continue
            j = finalists[0]
            # Taking a candidate that another dispute still wants would steal it.
            if any((k, j) in grid for k in disputes if k != i):
                continue
            _, score, evidence = grid[(i, j)]
            assign(i, j, score, evidence + ["dispute settled: last candidate left"])
            del disputes[i]
            changed = True

    # --- remaining disputes: reported, never decided ----------------------
    # A disputed candidate is neither matched nor unmatched: it waits for the
    # operator. Counting it as "extra" would add a false mismatch to the ambiguity.
    waiting = set()
    for i in sorted(disputes):
        candidates = [j for j in sorted(free_target) if (i, j) in grid]
        if not candidates:                # all went elsewhere: simply missing
            free_ref.add(i)
            continue
        result.ambiguous.append(_ambiguity(reference, target, i, candidates, disputes[i]))
        waiting.update(candidates)

    result.reference_only = sorted(free_ref)
    result.target_only = sorted((free_target - waiting) | exclusions)
    return result
