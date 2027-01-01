"""PDF report: context, HTML and PDF."""

import copy

import pytest

from concordance.comparison import compare_analysis, comparison_to_dict
from concordance.reporting import build_context, generate_report, render_html
from concordance.reporting.generate import _weasyprint

from .data import SCENARIO, run_chain, seed_summary


@pytest.fixture(scope="module")
def inputs():
    _, comparison = run_chain(SCENARIO)
    return seed_summary(comparison), comparison


def test_overall_verdict(inputs):
    verdict = build_context(*inputs)["verdict"]
    assert verdict["label"] == "Mismatches found" and verdict["css"] == "err"


def test_net_gap_between_invoiced_and_ordered(inputs):
    gap = build_context(*inputs)["net_gap"]
    assert gap["delta"] == "+14.400"                       # 24 x (12.500 - 11.900)
    assert gap["note"] == "over-invoiced · 109.800 not invoiced"


def test_html_shows_the_products(inputs):
    assert "BLOCUS BRASS PADLOCK 60 MM" in render_html(build_context(*inputs))


def test_html_escapes_a_hostile_description(inputs):
    summary, comparison = inputs
    hostile = copy.deepcopy(comparison)
    hostile["products"][0]["description"] = "<script>alert(1)</script>"
    hostile["products"][0]["lines"]["PO"]["description"] = "<script>alert(1)</script>"
    assert "<script" not in render_html(build_context(summary, hostile))


def test_comparison_impossible_without_a_po():
    comparison = comparison_to_dict(compare_analysis({"DN": {"lines": []}}))
    context = build_context({"documents": []}, comparison)
    assert context["verdict"]["label"] == "Comparison impossible"


@pytest.mark.skipif(_weasyprint() is False, reason="WeasyPrint needs the Pango library")
def test_pdf_is_generated(inputs, tmp_path):
    data = generate_report(*inputs, tmp_path / "sub" / "report.pdf").read_bytes()
    assert data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF")
