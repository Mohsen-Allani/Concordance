# Architecture

## Overview

Concordance is a pipeline of ten stages. Each stage takes the output of the one before it. Only two of them call a model, which limits the cost and the part of the result that can vary.

| Stage | Module | Role | Calls the model |
|---|---|---|---|
| L0 | `stages/ingestion.py` | Split the PDF, render the pages at 300 dpi, count the text characters | no |
| L1 | `stages/detection.py` | Native page or scanned page (number of characters) | no |
| L2 | `stages/preprocessing.py` | Straighten, denoise and raise the contrast, scans only | no |
| L3 | `stages/classification.py` | Type of each page: purchase order (PO), delivery note (DN), invoice or other | yes |
| L4 | `stages/grouping.py` | Group consecutive pages into documents, check that the PDF is usable | no |
| L5 | `stages/extraction.py` | Page images to JSON, with one response schema per type | yes |
| L6 | `stages/normalization.py` | Exact decimal amounts, ISO dates, raw strings kept | no |
| L7 | `validation/` | Arithmetic solver, discounts, verdict and confidence of each document | no |
| L8 | `comparison/` | Matching of the lines, with the PO as the reference | no |
| L9 | `reporting/`, `db/` | PDF report and PostgreSQL | no |

`pipeline.py` runs L0 to L9 and writes each intermediate result in `data/outputs/<pdf>/`. `replay.py` runs L6 to L9 again from those files, without calling the model.

## Design principles

- **The extraction is the only expensive step.** Its raw output is kept in the database and on disk. Everything after it can be replayed for free, with the same result.
- **A revision is a constraint, not an edit.** A correction is applied before the matching and the chain is replayed in full, so the same documents and revisions always give the same result.
- **Tolerances come from the document.** They follow the decimals it prints (three for the Tunisian dinar) and the structure of its amounts. A fixed threshold would break when the amounts change scale.
- **The purchase order is the reference.** The delivery note and the invoice are both matched with it. The comparison between the two is deduced from those matches.
- **Evidence comes in order.** Same reference, then a code found inside a description, then similar text. A code is strong when few lines carry it, whatever its length.
- **An ambiguity stays open.** It does not use up its candidates. When the operator settles it, the pair is locked before the matching runs again.
- **Semantic similarity can only refuse.** The optional embeddings can reject a match made on text, never one made on a code.
- **Failures are visible.** An uncertain result goes to a person. Reports are written in one operation and checked, so a truncated file is never served.

## Data model

Six tables in `db/models.py`: users, analyses, documents, product lines, results and reports. Amounts are `NUMERIC`, never floating point. The raw extraction, the validation, the comparison and the revisions are stored as JSONB.

## Web application

FastAPI serves a JSON API under `/api` ([api.md](api.md)). The interface is a React application in `frontend/`. Each user sees only their own analyses; sessions are JWT tokens. An upload runs as a background task and the interface asks for its progress.

## Limits

- The progress of the running analyses is kept in memory, so the API must run as a single process. The finished analyses are in the database.
- `/api/stats` reads the user's analyses in memory. This is fine for hundreds of them; thousands would need SQL aggregates.
- The two model stages call the Gemini SDK directly. Another model would need its own version of `classification.py` and `extraction.py`.
