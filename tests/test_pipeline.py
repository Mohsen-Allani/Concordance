"""Pipeline L0 -> L9 from end to end, with a fake Gemini client.

The native PDF of samples/ is processed in full: rendering, detection, classification,
grouping, extraction, validation, comparison, report, database. Only the model is
simulated; everything else is the real code.
"""

import copy
import json

import pytest

from concordance import config, pipeline, replay
from concordance.db import Analysis, new_session
from concordance.reporting.generate import _weasyprint

from .data import NATIVE_EXTRACTIONS, NATIVE_PAGE_TYPES, line
from .fakes import FakeGemini


def process(workspace, types=NATIVE_PAGE_TYPES, persist=False,
            extractions=NATIVE_EXTRACTIONS, **options):
    client = FakeGemini(types, extractions)
    summary = pipeline.process_pdf(client, workspace / "samples" / "native_sample.pdf",
                                   pipeline.load_schemas(), persist=persist, **options)
    return summary, client


@pytest.fixture
def analysis(workspace):
    """One run of the pipeline, without a database."""
    return *process(workspace), config.OUTPUTS_DIR / "native_sample"


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_whole_pipeline(analysis):
    summary, client, _ = analysis
    assert summary["status"] == "ok" and summary["pages"] == 3
    assert [g["type"] for g in summary["groups"]] == ["PO", "DN", "Invoice"]
    assert summary["errors"] == []
    assert client.calls == {"classification": 3, "extraction": 3}

    assert {d["type"]: d["verdict"] for d in summary["documents"]} == {
        "PO": "ok", "DN": "ok", "Invoice": "ok"}
    assert summary["comparison"] == {"products": 4, "matches": 4, "mismatches": 0, "ambiguous": 0}


def test_files_written_on_disk(analysis):
    _, _, out = analysis
    for name in ("detection.json", "classification.json", "grouping.json",
                 "comparison.json", "summary.json"):
        assert (out / name).is_file(), name
    assert len(list((out / "pages").glob("page_*.png"))) == 3
    assert {p.name for p in (out / "documents").glob("doc_*.json")
            if not p.stem.endswith("_validation")} == {
        "doc_01_PO.json", "doc_02_DN.json", "doc_03_Invoice.json"}
    assert not any(d["scanned"] for d in _read(out / "detection.json"))   # L2 never runs


def test_paths_are_relative_and_posix(analysis):
    summary, _, _ = analysis
    assert summary["pdf"] == "samples/native_sample.pdf"


def test_report_or_a_clear_error(analysis):
    summary, _, out = analysis
    if _weasyprint() is False:
        assert summary["report"] is None and "WeasyPrint" in summary["report_error"]
    else:
        pdf = out / "report.pdf"
        assert summary["report"] == config.portable(pdf)
        data = pdf.read_bytes()
        assert data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF")


def test_saved_in_the_database(workspace, db):
    summary, _ = process(workspace, persist=True)
    with new_session() as session:
        a = session.get(Analysis, summary["analysis_id"])
        assert a.status == "completed" and a.page_count == 3
        assert sorted(d.document_type for d in a.documents) == ["DN", "Invoice", "PO"]
        po = next(d for d in a.documents if d.document_type == "PO")
        assert po.number == "PO-2025/0142" and len(po.lines) == 4
        assert po.raw_extraction["number"] == "PO-2025/0142"      # raw output archived
        assert len(a.results) == 4


def test_an_ambiguous_match_waits_for_a_review(workspace, db):
    """Two products with the same quantity and price, two vague lines on the DN."""
    extractions = copy.deepcopy(NATIVE_EXTRACTIONS)
    order, delivery = (extractions[k] for k in ("PurchaseOrderExtract", "DeliveryNoteExtract"))
    order["lines"] += [line("NG-09", "Nitrile work gloves, size 9", "40", "3.200", "128.000"),
                       line("NG-10", "Nitrile work gloves, size 10", "60", "3.200", "192.000")]
    delivery["lines"] += [line(None, "Nitrile gloves, medium", "40", None, None),
                          line(None, "Nitrile gloves, large", "60", None, None)]
    del order["totals"]
    summary, _ = process(workspace, extractions=extractions, persist=True)
    assert summary["comparison"]["ambiguous"] == 2
    with new_session() as session:
        assert session.get(Analysis, summary["analysis_id"]).status == "needs_review"


def test_out_of_scope_before_any_extraction(workspace):
    """A PDF without a PO is refused before any extraction call, so it costs nothing."""
    summary, client = process(workspace, ["DN", "Invoice", "Invoice"])
    assert summary["status"] == "out_of_scope"
    assert "no PO page found" in summary["errors"]
    assert client.calls["extraction"] == 0 and summary["comparison"] is None


def test_progress_is_reported(workspace):
    steps = []
    process(workspace, progress=lambda step, detail: steps.append(step))
    assert sorted(set(steps)) == [1, 2, 3, 4, 5]


def test_schemas_loaded_without_the_schema_key():
    schemas = pipeline.load_schemas()
    assert set(schemas) == {"PO", "DN", "Invoice"}
    assert all("$schema" not in s for s in schemas.values())
    assert {s["title"] for s in schemas.values()} == set(NATIVE_EXTRACTIONS)


def test_client_without_an_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(config.MissingConfigError, match="GEMINI_API_KEY"):
        pipeline.make_client()


# ----------------------------------------------------------- replay of L6 -> L9

def test_replay_gives_the_same_comparison(analysis):
    _, _, out = analysis
    before = _read(out / "comparison.json")
    replay.compare_folder(out)
    assert _read(out / "comparison.json") == before


def test_list_the_lines(analysis, capsys):
    _, _, out = analysis
    assert replay.revise_folder(out, None) == 0
    output = capsys.readouterr().out
    assert "[0]" in output and "Galvanised steel sheet" in output


def test_revision_replayed_from_the_disk(analysis, capsys):
    _, _, out = analysis
    assert replay.revise_folder(out, {"PO↔DN": {"detached": [0]}}) == 0
    assert _read(out / "comparison.json")["totals"]["mismatches"] == 2   # one missing, one extra
    assert _read(out / "summary.json")["comparison"]["mismatches"] == 2
    assert replay.revise_folder(out, {"PO↔DN": {"assignments": {"99": [0]}}}) == 1
    assert "revision refused" in capsys.readouterr().out


def test_folder_without_documents(workspace, capsys):
    (config.OUTPUTS_DIR / "empty").mkdir(parents=True)
    replay.compare_all(["empty"])
    assert "no documents/ folder" in capsys.readouterr().out
