"""Configuration and portable paths."""

import pytest

from concordance import config


def test_path_inside_the_project_is_relative(workspace):
    p = workspace / "data" / "outputs" / "x" / "report.pdf"
    assert config.portable(p) == "data/outputs/x/report.pdf"
    assert config.portable("samples/a.pdf") == "samples/a.pdf"


def test_path_outside_the_project_stays_absolute(workspace, tmp_path_factory):
    elsewhere = tmp_path_factory.mktemp("other") / "f.pdf"
    assert config.portable(elsewhere) == elsewhere.resolve().as_posix()


def test_schemas_are_inside_the_package():
    assert all(p.is_file() for p in config.SCHEMAS.values())
    assert config.SCHEMAS_DIR.parent == config.PACKAGE_DIR


def test_required_variable_missing(monkeypatch):
    monkeypatch.delenv("AN_ABSENT_VARIABLE", raising=False)
    with pytest.raises(config.MissingConfigError, match="AN_ABSENT_VARIABLE"):
        config.require_env("AN_ABSENT_VARIABLE")


def test_original_name_of_an_uploaded_file():
    assert config.original_name("data/uploads/order__20260714_093000.pdf") == "order.pdf"
    assert config.original_name("samples/native_sample.pdf") == "native_sample.pdf"
