"""Validated documents -> canonical lines that can be compared.

The three types of documents do not have the same fields: a DN usually has no
price, an invoice has a VAT rate per line. Instead of testing the type of the
document in every comparison, each line is turned into one common structure where
an absent field is None. The comparison then depends on which fields are present,
never on the type of the document.

Nothing is ever removed from a description: the codes and specifications it holds
are copied into the candidate keys. One key too many has no effect, since it will
meet no counterpart, while a removal would destroy information that exists nowhere
else.
"""

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal

# One form for the dimension separators: 4.8X16, 4,8*16 and 4.8×16 are the same
# item, depending on the supplier who prints it.
_DIM = {"×": "*", "X": "*", "·": "."}

# Known units, in French and English, brought to one form. An unknown unit is kept
# as it is rather than guessed. ML is left out on purpose: it means millilitre as
# often as linear metre.
_UNITS = {
    "PC": "PCE", "PCE": "PCE", "PCS": "PCE", "PIECE": "PCE", "PIECES": "PCE",
    "U": "PCE", "UN": "PCE", "UNITE": "PCE", "UNITES": "PCE", "EA": "PCE",
    "KG": "KG", "KGS": "KG", "KILO": "KG", "KILOS": "KG",
    "G": "G", "GR": "G", "GRAMME": "G", "GRAMMES": "G",
    "L": "L", "LT": "L", "LITRE": "L", "LITRES": "L",
    "M": "M", "MT": "M", "METRE": "M", "METRES": "M", "MTR": "M",
    "M2": "M2", "M²": "M2", "M3": "M3", "M³": "M3",
    "BTE": "BTE", "BOITE": "BTE", "BOX": "BTE",
    "JEU": "JEU", "JEUX": "JEU", "LOT": "LOT",
}

_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9./*+\-]*")

# Labels that come before a code without being part of it: "REF 2110160" means the
# code 2110160. Without this, removing the spaces would glue the label to the code
# (REF2110160) and the key would never meet its counterpart. A separator is
# required after the label: "REFA123" is left alone, nothing proves that REF is a
# label there.
_NOISE_LABEL = re.compile(r"^(?:REF|SPEC|NO?|NUM)[\s.:°#-]+", re.IGNORECASE)


def strip_label(value):
    """Remove a leading label ("ref", "no."...) from a declared code."""
    if value is None:
        return None
    return _NOISE_LABEL.sub("", str(value).strip()) or None


def _deaccent(text):
    stripped = unicodedata.normalize("NFKD", text)
    return "".join(c for c in stripped if not unicodedata.combining(c))


def normalize_key(value):
    """Canonical form of a code. Case, accents, separators and leading zeros are
    neutralised, so that "ref 81105 TN" and "81105TN" are the same."""
    if value is None:
        return None
    text = _deaccent(str(value)).upper()
    for src, dst in _DIM.items():
        text = text.replace(src, dst)
    text = re.sub(r"[\s_,]+", "", text)
    text = re.sub(r"^0+(?=\d)", "", text)
    return text or None


def normalize_identifier(value):
    """Canonical form of an official identifier (tax number, document number). All
    punctuation is removed: "31320K/A/M000" and "31320K/A/M/000" are the same
    taxpayer, and the place of the slashes changes from one document to another."""
    if value is None:
        return None
    text = re.sub(r"[^A-Z0-9]+", "", _deaccent(str(value)).upper())
    text = re.sub(r"^0+(?=\d)", "", text)
    return text or None


def normalize_unit(value):
    if value is None:
        return None
    text = re.sub(r"[\s.]+", "", _deaccent(str(value)).upper())
    return _UNITS.get(text, text) or None


def normalize_description(value):
    """Description reduced to a sequence of comparable words. The original text
    stays untouched in the canonical line; this is only an index of it."""
    if value is None:
        return ""
    text = _deaccent(str(value)).upper()
    for src, dst in _DIM.items():
        text = text.replace(src, dst)
    text = re.sub(r"[^A-Z0-9./*+\-]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _is_candidate_code(token):
    """A piece of description that may be a code or a specification, and so link
    two documents. Short numbers are left out: "100" is found everywhere and
    identifies nothing."""
    if len(token) < 3 or not any(c.isdigit() for c in token):
        return False
    if token.isdigit() and len(token) < 4:
        return False
    return True


def extract_codes(description):
    """Candidate codes and specifications found in a description."""
    found = []
    for raw in _TOKEN.findall(normalize_description(description)):
        key = normalize_key(raw)
        if key and _is_candidate_code(key) and key not in found:
            found.append(key)
    return found


@dataclass
class CanonicalLine:
    document_type: str
    indices: tuple = ()                  # original lines, several after a merge
    reference: str = None                # reference as read, not normalised
    keys: frozenset = frozenset()        # normalised references, exact link
    bridges: frozenset = frozenset()     # codes found in the description
    description: str = ""
    description_norm: str = ""
    unit: str = None
    unit_norm: str = None
    quantity: Decimal = None
    unitPrice: Decimal = None
    discountRate: Decimal = None
    amount: Decimal = None
    merged: bool = False

    @property
    def codes(self):
        """Every code of the line, from its reference and its description."""
        return set(self.keys) | set(self.bridges)

    @property
    def haystack(self):
        """Text in which a code of the other document is searched.

        Spaces are removed and the codes joined: "4 MM" and "4MM" become the same
        string, and "12*40" is found in "M12*40". Differences of typing from one
        supplier to another are almost always a space or a prefix.
        """
        return (self.description_norm.replace(" ", "")
                + "|" + "|".join(sorted(self.codes)))

    def label(self):
        return self.reference or self.description or f"line {self.indices}"


def _to_line(doc_type, index, raw):
    declared = raw.get("embeddedReferences") or []
    bridges = {normalize_key(strip_label(r)) for r in declared}
    bridges.discard(None)
    bridges |= set(extract_codes(raw.get("description")))
    key = normalize_key(strip_label(raw.get("reference")))
    bridges.discard(key)
    return CanonicalLine(
        document_type=doc_type,
        indices=(index,),
        reference=raw.get("reference"),
        keys=frozenset({key}) if key else frozenset(),
        bridges=frozenset(bridges),
        description=raw.get("description") or "",
        description_norm=normalize_description(raw.get("description")),
        unit=raw.get("unit"),
        unit_norm=normalize_unit(raw.get("unit")),
        quantity=raw.get("quantity"),
        unitPrice=raw.get("unitPrice"),
        discountRate=raw.get("discountRate"),
        amount=raw.get("amount"),
    )


def _sum(values):
    present = [v for v in values if v is not None]
    return sum(present) if present else None


def _unanimous(values):
    """Value shared by all the merged lines, otherwise None: an average would
    invent a price that is printed nowhere."""
    present = [v for v in values if v is not None]
    if not present or len(present) != len(values):
        return None
    return present[0] if all(v == present[0] for v in present) else None


def merge_lines(group):
    """Merge several lines into one. Quantities and amounts are added up; unit
    prices that differ become unknown rather than averaged."""
    if len(group) == 1:
        return group[0]
    first = group[0]
    return CanonicalLine(
        document_type=first.document_type,
        indices=tuple(i for ln in group for i in ln.indices),
        reference=first.reference,
        keys=frozenset().union(*(ln.keys for ln in group)),
        bridges=frozenset().union(*(ln.bridges for ln in group)),
        description=max((ln.description for ln in group), key=len),
        description_norm=max((ln.description_norm for ln in group), key=len),
        unit=first.unit,
        unit_norm=_unanimous([ln.unit_norm for ln in group]),
        quantity=_sum([ln.quantity for ln in group]),
        unitPrice=_unanimous([ln.unitPrice for ln in group]),
        discountRate=_unanimous([ln.discountRate for ln in group]),
        amount=_sum([ln.amount for ln in group]),
        merged=True,
    )


def canonicalize(doc, doc_type):
    """Validated document -> canonical lines, repeated references merged.

    Lines are merged only on an explicit and identical reference. Two lines without
    a reference are never merged on their description alone: nothing guarantees
    that they are the same item.
    """
    groups = {}
    for i, raw in enumerate(doc.get("lines") or []):
        line = _to_line(doc_type, i, raw)
        key = next(iter(line.keys), None)
        groups.setdefault(("line", i) if key is None else ("key", key), []).append(line)
    return [merge_lines(group) for group in groups.values()]
