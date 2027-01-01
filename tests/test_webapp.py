"""Web API from end to end, without the model or PostgreSQL.

An analysis is saved first (invented extractions -> L6 -> L7 -> L8 -> database), then
the API is used: dashboard, history, detail, revisions, upload.
"""

import pytest

from concordance import accounts, config
from concordance.db import save_analysis
from concordance.webapp import analyses, jobs

from .data import SCENARIO, run_chain, seed_summary


@pytest.fixture
def analysis_id(client, auth):
    """Analysis of the user who is logged in (fixture `auth`)."""
    user_id = client.get("/api/auth/me", headers=auth).json()["id"]
    doc_details, comparison = run_chain(SCENARIO)
    return save_analysis(seed_summary(comparison), doc_details, comparison, "completed",
                         user_id)


@pytest.fixture
def other_auth(client):
    """Headers of a second user, who has no analysis."""
    accounts.create_user("Other User", "other@example.com", "password456")
    r = client.post("/api/auth/token",
                    data={"username": "other@example.com", "password": "password456"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_users_are_isolated(client, analysis_id, other_auth):
    """A user can neither see nor change the analyses of another."""
    url = f"/api/analyses/{analysis_id}"
    assert client.get("/api/analyses", headers=other_auth).json() == []
    assert client.get("/api/stats", headers=other_auth).json()["total"] == 0
    assert client.get(url, headers=other_auth).status_code == 404
    assert client.get(f"{url}/report", headers=other_auth).status_code == 404
    revision = {"corrections": {"DN": {"1": {"quantity": "24"}}}}
    assert client.patch(f"{url}/revisions", headers=other_auth,
                        json=revision).status_code == 404


def test_health_needs_no_login(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


@pytest.mark.parametrize("route", ["/api/stats", "/api/analyses", "/api/analyses/1",
                                   "/api/auth/me"])
def test_protected_routes(client, route):
    assert client.get(route).status_code == 401


def test_dashboard(client, auth, analysis_id):
    r = client.get("/api/stats", headers=auth)
    assert r.status_code == 200
    s = r.json()
    assert s["total"] == 1 and s["products"] == 3
    assert s["matches"] == 1 and s["match_rate"] == 33
    assert s["month_mismatches"] == 2 and s["month_price_mismatches"] == 1
    assert len(s["activity"]) == 8 and len(s["recent"]) == 1


def test_history_and_detail(client, auth, analysis_id):
    r = client.get("/api/analyses", headers=auth)
    assert r.status_code == 200 and [a["id"] for a in r.json()] == [analysis_id]
    assert r.json()[0]["documents"] == ["PO", "DN", "Invoice"]

    r = client.get(f"/api/analyses/{analysis_id}", headers=auth)
    assert r.status_code == 200
    d = r.json()
    assert [x["type"] for x in d["document_details"]] == ["PO", "DN", "Invoice"]
    assert {p["key"]: p["status"] for p in d["comparison"]["products"]} == {
        "PO:0": "match",
        "PO:1": "mismatch",        # quantity on the DN, price on the invoice
        "PO:2": "missing",         # CT-14 neither delivered nor invoiced
    }


def test_unknown_analysis(client, auth):
    assert client.get("/api/analyses/999", headers=auth).status_code == 404


def test_correct_a_value(client, auth, analysis_id):
    """The padlocks delivered were really 24 (reading error): the quantity mismatch
    disappears, the price mismatch of the invoice stays."""
    revision = {"corrections": {"DN": {"1": {"quantity": "24"}}}, "matches": {}}
    r = client.patch(f"/api/analyses/{analysis_id}/revisions", headers=auth, json=revision)
    assert r.status_code == 200, r.text
    product = next(p for p in r.json()["comparison"]["products"] if p["key"] == "PO:1")

    def status(pair, field):
        return next(a["status"] for a in product["pairs"][pair]["axes"] if a["field"] == field)

    assert status("PO↔DN", "quantity") == "match"
    assert status("PO↔Invoice", "unitPrice") == "mismatch"
    assert r.json()["revisions"] == revision


def test_detach_a_line(client, auth, analysis_id):
    revision = {"corrections": {}, "matches": {"PO↔DN": {"detached": [0]}}}
    r = client.patch(f"/api/analyses/{analysis_id}/revisions", headers=auth, json=revision)
    assert r.status_code == 200, r.text
    extra = [p for p in r.json()["comparison"]["products"] if p["status"] == "extra"]
    assert [p["pairs"]["PO↔DN"]["detached"] for p in extra] == [True]


@pytest.mark.parametrize("revision, fragment", [
    ({"matches": {"PO↔DN": {"assignments": {"99": [0]}}}}, "does not exist"),
    ({"corrections": {"DN": {"1": {"quantity": "abc"}}}}, "invalid quantity"),
    ({"corrections": {"DN": {"1": {"unitPrice": "-3"}}}}, "negative"),
    ({"corrections": {"DN": {"1": {"discountRate": "150"}}}}, "out of range"),
    ({"corrections": {"DN": {"1": {"number": "X"}}}}, "cannot be corrected"),
    ({"corrections": {"DN": {"42": {"quantity": "1"}}}}, "does not exist"),
])
def test_invalid_revision_returns_422(client, auth, analysis_id, revision, fragment):
    r = client.patch(f"/api/analyses/{analysis_id}/revisions", headers=auth, json=revision)
    assert r.status_code == 422, r.text
    assert fragment in r.json()["detail"]


def test_no_report(client, auth, analysis_id):
    assert client.get(f"/api/analyses/{analysis_id}/report", headers=auth).status_code == 404


# ------------------------------------------------------------------ upload

@pytest.fixture
def upload(client, auth, workspace, monkeypatch):
    """Upload of a PDF with the pipeline switched off (no model call)."""
    started = []
    monkeypatch.setattr(jobs, "run", lambda *args: started.append(args))

    def send(content, name="po.pdf", mime="application/pdf"):
        return client.post("/api/analyses", headers=auth, files={"file": (name, content, mime)})
    send.started = started
    return send


def test_valid_upload(upload, client, auth):
    r = upload(b"%PDF-1.4\n%minimal content\n", name="Purchase order é.pdf")
    assert r.status_code == 200, r.text
    assert len(upload.started) == 1
    files = list(config.UPLOADS_DIR.glob("*.pdf"))
    assert len(files) == 1 and files[0].name.startswith("Purchase_order_e__")

    job = client.get(f"/api/analyses/jobs/{r.json()['job']}", headers=auth)
    assert job.status_code == 200 and job.json()["status"] == "running"


@pytest.mark.parametrize("content, name, mime", [
    (b"PK\x03\x04", "x.zip", "application/zip"),
    (b"this is not a pdf", "x.pdf", "application/pdf"),
])
def test_upload_refuses_anything_but_a_pdf(upload, content, name, mime):
    assert upload(content, name, mime).status_code == 422


def test_upload_refuses_a_file_too_large(upload, monkeypatch):
    monkeypatch.setattr(analyses, "MAX_UPLOAD_BYTES", 100)
    assert upload(b"%PDF-" + b"0" * 200).status_code == 413


def test_unknown_job(client, auth):
    assert client.get("/api/analyses/jobs/unknown", headers=auth).status_code == 404
