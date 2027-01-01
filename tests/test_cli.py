"""Command line: arguments, and the commands that need no network."""

import pytest

from concordance import __version__, cli, config, pipeline
from concordance.reporting.generate import _weasyprint

from .data import NATIVE_EXTRACTIONS, NATIVE_PAGE_TYPES
from .fakes import FakeGemini


@pytest.fixture
def fake_model(monkeypatch):
    monkeypatch.setattr(pipeline, "make_client",
                        lambda: FakeGemini(NATIVE_PAGE_TYPES, NATIVE_EXTRACTIONS))


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_a_command_is_required():
    with pytest.raises(SystemExit) as exc:
        cli.main([])
    assert exc.value.code == 2


def test_run_without_a_database(workspace, fake_model, monkeypatch, capsys):
    monkeypatch.delenv("DATABASE_URL")
    assert cli.main(["run"]) == 0                       # default: samples/*.pdf
    output = capsys.readouterr()
    assert "4/4 match" in output.out
    assert "DATABASE_URL not set" in output.err


def test_run_with_a_database(workspace, db, fake_model, capsys):
    assert cli.main(["run", str(workspace / "samples" / "native_sample.pdf")]) == 0
    assert "saved in the database" in capsys.readouterr().out
    assert cli.main(["history"]) == 0
    assert "native_sample.pdf" in capsys.readouterr().out
    assert cli.main(["history", "1"]) == 0
    assert "PO  no. PO-2025/0142" in capsys.readouterr().out


def test_run_without_a_pdf(workspace):
    (workspace / "samples" / "native_sample.pdf").unlink()
    assert cli.main(["run", "--no-db"]) == 1


def test_run_without_an_api_key(workspace, monkeypatch, capsys):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert cli.main(["run", "--no-db"]) == 2
    assert "GEMINI_API_KEY" in capsys.readouterr().err


def test_compare_and_revise(workspace, fake_model, capsys):
    cli.main(["run", "--no-db"])
    capsys.readouterr()

    assert cli.main(["compare", "native_sample"]) == 0
    assert "PO↔DN" in capsys.readouterr().out
    assert cli.main(["revise", "native_sample"]) == 0
    assert cli.main(["revise", "unknown"]) == 2
    revisions = workspace / "revisions.json"
    revisions.write_text('{"PO↔DN": {"detached": [0]}}', encoding="utf-8")
    assert cli.main(["revise", "native_sample", str(revisions)]) == 0
    assert (config.OUTPUTS_DIR / "native_sample" / "comparison.json").is_file()


@pytest.mark.skipif(_weasyprint() is False, reason="WeasyPrint needs the Pango library")
def test_report(workspace, fake_model):
    cli.main(["run", "--no-db"])
    report = config.OUTPUTS_DIR / "native_sample" / "report.pdf"
    report.unlink()
    assert cli.main(["report", "native_sample"]) == 0
    assert report.is_file()


def _type_passwords(monkeypatch, *passwords):
    answers = iter(passwords)
    monkeypatch.setattr(cli, "getpass", lambda prompt="": next(answers))


def test_create_user(db, monkeypatch, capsys):
    _type_passwords(monkeypatch, "password123", "password123")
    assert cli.main(["create-user", "Test User", "u@example.com", "--role", "admin"]) == 0
    assert "User created" in capsys.readouterr().out

    _type_passwords(monkeypatch, "password123", "password123")
    assert cli.main(["create-user", "Duplicate", "u@example.com"]) == 1
    assert "already exists" in capsys.readouterr().err


def test_create_user_with_different_passwords(db, monkeypatch, capsys):
    _type_passwords(monkeypatch, "password123", "something-else-456")
    assert cli.main(["create-user", "A", "a@example.com"]) == 1
    assert "different" in capsys.readouterr().err
