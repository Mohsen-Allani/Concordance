# Operations

## Pango, for the PDF reports

WeasyPrint draws the reports with the Pango library. Without it the analyses still complete, and the report step gives a clear error.

- **Debian, Ubuntu**: `sudo apt install libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0`
- **macOS**: `brew install pango`
- **Windows**: install [MSYS2](https://www.msys2.org), then run `pacman -S mingw-w64-x86_64-pango` in its shell. The folder `C:\msys64\mingw64\bin` is found automatically; for another one, set `WEASYPRINT_DLL_DIR`.
- **Docker**: already in the image.

## PostgreSQL

```sql
CREATE USER concordance WITH PASSWORD 'change-me';
CREATE DATABASE concordance OWNER concordance;
```

Put the address in `DATABASE_URL`. Special characters in the password must be URL-encoded (`@` becomes `%40`).

```bash
alembic upgrade head                           # create or update the tables
alembic revision --autogenerate -m "message"   # after a change in db/models.py
```

## Configuration

Settings are environment variables or lines of a `.env` file at the root of the project ([.env.example](../.env.example)).

| Variable | Needed for | Purpose |
|---|---|---|
| `DATABASE_URL` | web application, `run` | PostgreSQL address |
| `SECRET_KEY` | web application | Signs the session tokens |
| `GEMINI_API_KEY` | `run`, uploads | Access to the model |
| `GEMINI_MODEL` | optional | Model name, `gemini-3.1-flash-lite` by default |
| `TOKEN_MINUTES` | optional | Length of a session, 480 by default |
| `CONCORDANCE_DATA_DIR` | optional | Folder of the results and uploads, `./data` by default |
| `CONCORDANCE_SEMANTIC_VETO` | optional | `0` turns off the semantic check of L8 |
| `WEASYPRINT_DLL_DIR` | Windows | Folder of the Pango DLLs |

The semantic check needs an optional and heavy package: `pip install -e ".[semantic]"`.

## Command line

| Command | What it does | Calls the model |
|---|---|---|
| `concordance run [pdf ...]` | Whole pipeline (`samples/*.pdf` by default) | yes |
| `concordance compare [folder ...]` | Replay L6 to L8 on saved extractions | no |
| `concordance report [folder ...]` | Generate the PDF reports again | no |
| `concordance revise <folder> [file.json]` | Replay the comparison with revisions | no |
| `concordance history [id]` | List the saved analyses, or show one | no |
| `concordance create-user NAME EMAIL` | Create an account | no |
| `concordance serve` | Start the API | no |

`concordance run --no-db` needs only a Gemini key. The results go to `data/outputs/<pdf name>/`.

## Data and security

- `data/` holds one folder per analysis and the uploaded PDFs. Back it up together with the database.
- These are business documents: restrict the access to `data/` and to the database, and use HTTPS outside a trusted network.
- Passwords are hashed with bcrypt. Use a long random `SECRET_KEY` and never commit `.env`.
- Anyone who can reach the application can create an account.
- The interface loads its fonts from Google Fonts.
