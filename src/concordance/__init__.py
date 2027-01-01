"""Concordance: automatic consistency check of purchase orders (PO), delivery
notes (DN) and invoices.

Pipeline L0 -> L9 (see docs/architecture.md):

    stages/      L0 to L6  ingestion, native/scan detection, preprocessing,
                           classification, grouping, extraction, normalisation
    validation/  L7        arithmetic solver, certification, confidence score
    comparison/  L8        three-way matching anchored on the purchase order
    reporting/   L9        PDF report
    db/          L9        PostgreSQL storage (SQLAlchemy 2.0)
    webapp/                FastAPI application
"""

__version__ = "1.1.0"
