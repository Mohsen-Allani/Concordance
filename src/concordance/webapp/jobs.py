"""Background runs of the pipeline and their progress.

An upload creates a job. The pipeline runs outside the request (BackgroundTasks) and
writes its progress in a registry kept in memory, which the interface reads at regular
intervals. The registry is lost on restart: the lasting result is in the database.
"""

import threading
import traceback
import uuid
from datetime import datetime

from concordance import pipeline

_JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()

_client = None
_schemas = None


def _resources():
    """Gemini client and schemas, loaded once and shared by every job."""
    global _client, _schemas
    if _client is None:
        _client = pipeline.make_client()
    if _schemas is None:
        _schemas = pipeline.load_schemas()
    return _client, _schemas


def create(file_name: str, user_id: int) -> str:
    job_id = uuid.uuid4().hex
    with _LOCK:
        _JOBS[job_id] = {
            "id": job_id, "file": file_name, "user_id": user_id,
            "status": "running", "step": 0, "detail": "Waiting…",
            "analysis_id": None, "out_of_scope": False, "error": None,
            "started_at": datetime.now().isoformat(timespec="seconds"),
        }
    return job_id


def get(job_id: str) -> dict | None:
    with _LOCK:
        job = _JOBS.get(job_id)
        return dict(job) if job else None


def _update(job_id: str, **fields):
    with _LOCK:
        if job_id in _JOBS:
            _JOBS[job_id].update(fields)


def run(job_id: str, pdf_path, user_id: int):
    """Body of the background task: the whole pipeline, from the PDF to the database."""
    def progress(step: int, detail: str):
        _update(job_id, step=step, detail=detail)

    try:
        client, schemas = _resources()
        summary = pipeline.process_pdf(client, pdf_path, schemas,
                                       progress=progress, user_id=user_id)
        _update(job_id, status="completed", step=5, detail="Analysis completed",
                analysis_id=summary["analysis_id"],
                out_of_scope=summary["status"] == "out_of_scope")
    except Exception as exc:
        traceback.print_exc()
        _update(job_id, status="failed", error=str(exc), detail="The analysis failed")
