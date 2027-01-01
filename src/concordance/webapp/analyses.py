"""Routes /api/analyses and /api/stats.

POST   /api/analyses                 upload a PDF and start its analysis
GET    /api/analyses/jobs/{job_id}   progress of the analysis
GET    /api/analyses                 saved analyses
GET    /api/analyses/{id}            documents and comparison of one analysis
PATCH  /api/analyses/{id}/revisions  save the revisions and replay L6 -> L9
GET    /api/analyses/{id}/report     PDF report
GET    /api/stats                    dashboard
"""

import re
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select

from concordance import config
from concordance.db import Analysis, User, new_session

from . import jobs
from .auth import current_user
from .revisions import apply_revisions

router = APIRouter(prefix="/api", tags=["analyses"])

MAX_UPLOAD_BYTES = 20 * 1024 * 1024

MISMATCHES = ("mismatch", "missing", "extra")
DOCUMENT_ORDER = ("PO", "DN", "Invoice")


def _safe_stem(name: str) -> str:
    stem = unicodedata.normalize("NFKD", Path(name).stem)
    stem = stem.encode("ascii", "ignore").decode()
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "document"
    return stem[:80]


# --------------------------------------------------------------------- upload

@router.post("/analyses")
async def upload(background: BackgroundTasks,
                 file: UploadFile = File(...),
                 user: User = Depends(current_user)):
    if (file.content_type or "").lower() not in ("application/pdf", "application/x-pdf"):
        raise HTTPException(422, "Only a PDF document is accepted")
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File too large (20 MB maximum)")
    if not content.startswith(b"%PDF"):
        raise HTTPException(422, "This file does not look like a valid PDF")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    config.UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    pdf_path = config.UPLOADS_DIR / f"{_safe_stem(file.filename or '')}__{timestamp}.pdf"
    pdf_path.write_bytes(content)

    job_id = jobs.create(file.filename or pdf_path.name, user.user_id)
    background.add_task(jobs.run, job_id, pdf_path, user.user_id)
    return {"job": job_id, "file": file.filename}


@router.get("/analyses/jobs/{job_id}")
def job_progress(job_id: str, user: User = Depends(current_user)):
    job = jobs.get(job_id)
    if job is None or job["user_id"] != user.user_id:
        raise HTTPException(404, "Job not found")
    return job


# ------------------------------------------------------------- saved analyses

def _in_order(documents) -> list:
    """PO, DN, Invoice: the database gives no order, and it changes after a revision."""
    return sorted(documents, key=lambda d: DOCUMENT_ORDER.index(d.document_type))


def _overview(a: Analysis) -> dict:
    return {
        "id": a.analysis_id,
        "file": config.original_name(a.file_name),
        "date": a.created_at.isoformat(timespec="minutes"),
        "status": a.status,
        "pages": a.page_count,
        "confidence": _number(a.confidence),
        "documents": [d.document_type for d in _in_order(a.documents)],
        "totals": (a.comparison or {}).get("totals"),
        "report": a.report is not None,
    }


def _number(value) -> float | None:
    return None if value is None else float(value)


def _own_analyses(user: User):
    """Base query: only the analyses of the user who is logged in."""
    return select(Analysis).where(Analysis.user_id == user.user_id)


def _own_analysis(session, analysis_id: int, user: User) -> Analysis:
    """The analysis if it belongs to the user, otherwise 404: the same answer as for an
    analysis that does not exist, so that nothing is revealed."""
    a = session.get(Analysis, analysis_id)
    if a is None or a.user_id != user.user_id:
        raise HTTPException(404, "Analysis not found")
    return a


@router.get("/analyses")
def list_analyses(user: User = Depends(current_user)):
    with new_session() as session:
        rows = session.scalars(
            _own_analyses(user).order_by(Analysis.created_at.desc())).all()
        return [_overview(a) for a in rows]


@router.get("/analyses/{analysis_id}")
def analysis_detail(analysis_id: int, user: User = Depends(current_user)):
    with new_session() as session:
        a = _own_analysis(session, analysis_id, user)
        details = []
        for d in _in_order(a.documents):
            corrected = (d.validation or {}).get("corrected_document") or {}
            details.append({
                "type": d.document_type,
                "number": d.number,
                "date": d.document_date.isoformat() if d.document_date else None,
                "currency": d.currency,
                "is_scanned": d.is_scanned,
                "verdict": d.verdict,
                "confidence": _number(d.confidence),
                "supplier": corrected.get("supplier"),
                "customer": corrected.get("customer"),
                "totals": corrected.get("totals"),
                "line_count": len(d.lines),
            })
        return {
            **_overview(a),
            "errors": a.errors or [],
            "document_details": details,
            "comparison": a.comparison,
            "revisions": a.revisions,
        }


@router.patch("/analyses/{analysis_id}/revisions")
def revise(analysis_id: int, revisions: dict, user: User = Depends(current_user)):
    with new_session() as session:
        _own_analysis(session, analysis_id, user)
    apply_revisions(analysis_id, revisions)
    return analysis_detail(analysis_id, user)


@router.get("/analyses/{analysis_id}/report")
def download_report(analysis_id: int, user: User = Depends(current_user)):
    with new_session() as session:
        a = _own_analysis(session, analysis_id, user)
        if a.report is None:
            raise HTTPException(404, "No report for this analysis")
        path = config.ROOT / a.report.file_path
        if not path.is_file():
            raise HTTPException(410, "The report file is no longer on the disk")
        return FileResponse(path, media_type="application/pdf",
                            filename=f"report_{Path(a.file_name).stem}.pdf")


# ------------------------------------------------------------------ dashboard

def _has_price_mismatch(product: dict) -> bool:
    return any(axis["field"] == "unitPrice" and axis["status"] == "mismatch"
               for pair in product["pairs"].values() for axis in pair.get("axes") or [])


@router.get("/stats")
def stats(user: User = Depends(current_user)):
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)

    with new_session() as session:
        analyses = session.scalars(
            _own_analyses(user).order_by(Analysis.created_at.desc())).all()
        dated = [(a.created_at.replace(tzinfo=None), a) for a in analyses]
        totals = [(a.comparison or {}).get("totals") or {} for a in analyses]
        products = sum(t.get("products", 0) for t in totals)
        matches = sum(t.get("matches", 0) for t in totals)
        month_mismatches = [p for date, a in dated if date >= month_start
                            for p in (a.comparison or {}).get("products", [])
                            if p["status"] in MISMATCHES]

        activity = []
        for k in range(7, -1, -1):
            monday = week_start - timedelta(weeks=k)
            week = [a for date, a in dated if monday <= date < monday + timedelta(weeks=1)]
            activity.append({
                "label": f"W{monday.isocalendar().week:02d}",
                "analyses": len(week),
                "with_mismatches": sum(
                    1 for a in week
                    if ((a.comparison or {}).get("totals") or {}).get("mismatches")),
            })

        return {
            "total": len(analyses),
            "this_week": sum(1 for date, _ in dated if date >= week_start),
            "to_review": sum(1 for a in analyses if a.status == "needs_review"),
            "products": products,
            "matches": matches,
            "match_rate": round(100 * matches / products) if products else None,
            "month_mismatches": len(month_mismatches),
            "month_price_mismatches": sum(map(_has_price_mismatch, month_mismatches)),
            "activity": activity,
            "recent": [_overview(a) for a in analyses[:5]],
        }
