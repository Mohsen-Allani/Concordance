"""Entry point of the web application.

    concordance serve --reload
    (or: uvicorn concordance.webapp.main:app --reload)

Serves the API under /api. The interface is the React application of `frontend/`,
which sends its /api requests here.
"""

from fastapi import FastAPI

from . import analyses, auth

app = FastAPI(title="Concordance", docs_url="/api/docs", redoc_url=None,
              openapi_url="/api/openapi.json")

app.include_router(auth.router)
app.include_router(analyses.router)


@app.get("/api/health", tags=["health"])
def health():
    """Used by Docker to know that the server is up. Does not touch the database."""
    return {"status": "ok"}
