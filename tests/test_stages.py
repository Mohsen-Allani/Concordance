"""Single stages of the pipeline: grouping (L4), normalisation (L6), native or scanned
(L1), rendering (L0) and cleaning (L2)."""

from datetime import date
from decimal import Decimal

import cv2
import numpy as np
import pytest

from concordance import config
from concordance.stages.detection import is_native
from concordance.stages.grouping import group_pages, validate_scope
from concordance.stages.ingestion import ingest
from concordance.stages.normalization import normalize_document, parse_date, parse_decimal
from concordance.stages.preprocessing import preprocess

# ---------------------------------------------------------------- L4 grouping


def test_groups_keep_the_order_of_appearance():
    assert group_pages(["PO", "PO", "DN", "Invoice", "DN"]) == [
        {"type": "PO", "pages": [1, 2]},
        {"type": "DN", "pages": [3, 5]},
        {"type": "Invoice", "pages": [4]}]


@pytest.mark.parametrize("pages, errors", [
    (["PO", "DN"], []),
    (["PO", "Invoice"], []),
    (["PO", "DN", "Invoice"], []),
    (["DN", "Invoice"], ["no PO page found"]),
    (["PO", "PO"], ["expected at least 1 DN or 1 Invoice, none found"]),
    (["PO", "DN", "OTHER"], ["1 page(s) not recognised"]),
])
def test_scope(pages, errors):
    assert validate_scope(group_pages(pages)) == errors


# ------------------------------------------------------------ L6 normalisation

@pytest.mark.parametrize("raw, expected", [
    ("37,500", Decimal("37.500")),
    ("1 282,50", Decimal("1282.50")),
    ("1\u00a0282,50", Decimal("1282.50")),     # non-breaking space
    ("1.234,567", Decimal("1234.567")),        # decimal comma, dot for thousands
    ("1,234.50", Decimal("1234.50")),          # decimal point, comma for thousands
    ("1.234.567", Decimal("1234567")),         # several dots: thousands
    ("-5,5", Decimal("-5.5")),
    ("19 %", Decimal("19")),
    ("3 276,05 DT", Decimal("3276.05")),
    (12, Decimal("12")),
])
def test_parse_decimal(raw, expected):
    assert parse_decimal(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "  ", "abc", "-", "."])
def test_parse_decimal_without_a_number(raw):
    assert parse_decimal(raw) is None


def test_parse_decimal_keeps_the_printed_decimals():
    """The tolerances of L7 come from the number of decimals printed."""
    assert parse_decimal("85,50").as_tuple().exponent == -2
    assert parse_decimal("0,185").as_tuple().exponent == -3


def test_parse_date_day_first():
    assert parse_date("12/07/2026") == date(2026, 7, 12)
    assert parse_date("31/07/2025") == date(2025, 7, 31)
    assert parse_date(None) is None
    assert parse_date("not a date") is None


def test_normalize_document():
    raw = {"number": "X", "date": "12/03/2025",
           "lines": [{"quantity": "15", "unitPrice": "85,50",
                      "amount": "1 282,50", "discountRate": None,
                      "deliveryDate": "25/03/2025", "description": "Steel sheet"}],
           "totals": {"subtotal": "3 276,05", "vatRate": "19", "note": "x"},
           "linkedReferences": {"poNumber": "PO-1", "poDate": "01/03/2025"}}
    n = normalize_document(raw)
    line = n["lines"][0]
    assert n["date"] == date(2025, 3, 12)
    assert line["amount"] == Decimal("1282.50") and line["discountRate"] is None
    assert line["deliveryDate"] == date(2025, 3, 25)
    assert n["totals"]["subtotal"] == Decimal("3276.05") and n["totals"]["note"] == "x"
    assert n["linkedReferences"]["poDate"] == date(2025, 3, 1)
    assert raw["lines"][0]["quantity"] == "15"      # the input is not modified


# ---------------------------------------------------- L1 detection, L0 rendering

def test_native_or_scanned():
    assert is_native(config.TEXT_THRESHOLD, config.TEXT_THRESHOLD)
    assert not is_native(config.TEXT_THRESHOLD - 1, config.TEXT_THRESHOLD)


def test_rendering_of_the_native_pdf(workspace, tmp_path):
    pages = ingest(workspace / "samples" / "native_sample.pdf", tmp_path / "pages", dpi=72)
    assert [p["page"] for p in pages] == [1, 2, 3]
    assert all(p["chars"] > config.TEXT_THRESHOLD for p in pages)
    assert all((tmp_path / "pages" / f"page_{i:02d}.png").is_file() for i in (1, 2, 3))


# ------------------------------------------------------------------ L2 cleaning

def test_cleaning_writes_the_image(tmp_path):
    page = np.full((400, 300), 255, np.uint8)
    cv2.putText(page, "PURCHASE ORDER", (20, 200), cv2.FONT_HERSHEY_SIMPLEX, 0.8, 0, 2)
    src, out = tmp_path / "scan.png", tmp_path / "scan_proc.png"
    cv2.imwrite(str(src), page)
    assert preprocess(src, out) == out
    img = cv2.imread(str(out), cv2.IMREAD_GRAYSCALE)
    assert img is not None and img.ndim == 2 and img.shape[0] >= 300


@pytest.mark.parametrize("tilt", [-6, -1.8, 0, 2.5, 7])
def test_a_crooked_scan_is_straightened(tmp_path, tilt):
    """A page of text lines under a long black rule, turned by `tilt` degrees: the rule
    must come back horizontal."""
    page = np.full((1400, 1000), 245, np.uint8)
    cv2.rectangle(page, (100, 200), (900, 206), 0, -1)
    for y in range(300, 1200, 45):
        cv2.putText(page, "2110160   Brass padlock 60 mm   24   pcs", (110, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, 60, 2)
    turn = cv2.getRotationMatrix2D((500, 700), tilt, 1.0)
    src, out = tmp_path / "scan.png", tmp_path / "clean.png"
    cv2.imwrite(str(src), cv2.warpAffine(page, turn, (1000, 1400), borderValue=245))

    preprocess(src, out)
    _, _, boxes, _ = cv2.connectedComponentsWithStats(
        (cv2.imread(str(out), cv2.IMREAD_GRAYSCALE) < 128).astype(np.uint8))
    rule = max(boxes[1:], key=lambda box: box[cv2.CC_STAT_WIDTH])
    # 800 px long: a rule still turned by 0.5 degree would be 7 px higher.
    assert rule[cv2.CC_STAT_WIDTH] > 780 and rule[cv2.CC_STAT_HEIGHT] <= 14
