# API reference

FastAPI generates an interactive documentation at `/api/docs` when the server runs.

Every route except `/api/health`, `/api/auth/token` and `/api/auth/register` requires `Authorization: Bearer <token>`.

## Authentication

| Method | Path | Description |
|---|---|---|
| POST | `/api/auth/token` | OAuth2 password form (`username` is the e-mail). Returns `access_token` and the user. |
| POST | `/api/auth/register` | Create an account (JSON: `name`, `email`, `password`). Same answer as `/api/auth/token`. |
| GET | `/api/auth/me` | Current user |

## Analyses

| Method | Path | Description |
|---|---|---|
| POST | `/api/analyses` | Upload a PDF (`multipart`, field `file`, 20 MB maximum). Returns a job id. |
| GET | `/api/analyses/jobs/{job_id}` | Progress (steps 1 to 5), then the id of the analysis |
| GET | `/api/analyses` | The user's analyses, the latest first |
| GET | `/api/analyses/{id}` | Documents, comparison and revisions |
| PATCH | `/api/analyses/{id}/revisions` | Apply revisions and replay L6 to L9 |
| GET | `/api/analyses/{id}/report` | Download the PDF report |
| GET | `/api/stats` | Figures of the dashboard |
| GET | `/api/health` | Is the server running? |

An upload is refused with `422` when the file is not a PDF and with `413` when it is too large.

## Revisions

The body of the `PATCH` is the complete state of the revisions, not a change. It is stored with the analysis.

```json
{
  "corrections": {
    "DN": { "3": { "quantity": "60" } }
  },
  "matches": {
    "PO↔DN": { "assignments": { "0": [2, 4] }, "detached": [5] },
    "PO↔Invoice": { "assignments": { "1": [0] } }
  }
}
```

- `corrections`: type of document, then number of the line, then the fields as they are printed. The fields are `reference`, `description`, `unit`, `quantity`, `unitPrice`, `discountRate` and `amount`. An invalid value returns `422`.
- `matches`: `assignments` gives the lines of the document that belong to each line of the purchase order, and `detached` the lines to leave without a match.
- Lines are numbered from 0, in the order of the original document.

`concordance revise <folder> file.json` takes only the content of `matches`:

```json
{ "PO↔DN": { "detached": [0] } }
```

Without a file, it prints every line with its number and the open ambiguities.
