"""Point d'entrée de l'application web.

    concordance serve --reload
    (ou : uvicorn concordance.webapp.main:app --reload)

Sert l'API sous /api. L'interface est l'application React de `frontend/`.
"""

from fastapi import FastAPI

from . import analyses, auth

app = FastAPI(title="Concordance — contrôle des documents fournisseurs",
              docs_url="/api/docs", openapi_url="/api/openapi.json")

app.include_router(auth.router)
app.include_router(analyses.router)


@app.get("/api/health", tags=["health"])
def health():
    """Sonde de disponibilité (Docker, supervision). Ne touche pas la base."""
    return {"status": "ok"}
