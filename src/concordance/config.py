"""Central configuration.

Everything that changes from one machine to another is an environment variable,
read from the process environment or from a `.env` file at the project root (see
`.env.example`). No sensitive value is written in the code.

Paths start from the project root, not from the current directory: the pipeline
behaves the same wherever it is started.
"""

import os
import re
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

PACKAGE_DIR = Path(__file__).resolve().parent


class MissingConfigError(RuntimeError):
    """A required environment variable is missing. The message is for the user:
    it says what to set and where."""


def _find_root() -> Path:
    """Project root: CONCORDANCE_ROOT if set, otherwise the source repository
    (the folder holding pyproject.toml), otherwise the current directory (the
    case of a non-editable install)."""
    forced = os.environ.get("CONCORDANCE_ROOT")
    if forced:
        return Path(forced).resolve()
    candidate = PACKAGE_DIR.parents[1]
    if (candidate / "pyproject.toml").is_file():
        return candidate
    return Path.cwd().resolve()


ROOT = _find_root()

# The .env of the root first, then the one found from the current directory. A
# variable already set in the environment is never overwritten.
load_dotenv(ROOT / ".env")
load_dotenv(find_dotenv(usecwd=True))

# ----------------------------------------------------------------------- paths

SAMPLES_DIR = ROOT / "samples"
DATA_DIR = Path(os.environ.get("CONCORDANCE_DATA_DIR") or ROOT / "data")
OUTPUTS_DIR = DATA_DIR / "outputs"     # files of each analysis (JSON, pages, report)
UPLOADS_DIR = DATA_DIR / "uploads"     # PDFs uploaded through the web application
SCHEMAS_DIR = PACKAGE_DIR / "schemas"  # JSON schemas sent to the model (L5)

SCHEMAS = {
    "PO": SCHEMAS_DIR / "po_schema.json",
    "DN": SCHEMAS_DIR / "dn_schema.json",
    "Invoice": SCHEMAS_DIR / "invoice_schema.json",
}

# ----------------------------------------------------------------------- model

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.1-flash-lite")

RENDER_DPI = 300
TEXT_THRESHOLD = 20   # below this many characters, the page is treated as a scan

# Semantic veto in L8: active if sentence-transformers is installed, silently
# ignored otherwise. It only applies to text similarity, never against a code.
SEMANTIC_VETO = os.environ.get("CONCORDANCE_SEMANTIC_VETO", "1").lower() not in (
    "0", "false", "no", "off")

# ---------------------------------------------------------------------- report

# WeasyPrint (L9) needs Pango, a system library that pip does not install. Linux
# and macOS find it on their own. On Windows it comes with MSYS2 and is not in the
# PATH: set WEASYPRINT_DLL_DIR in .env, or let the function below find the
# default MSYS2 folder.


def _default_dll_dir() -> str | None:
    if os.name == "nt":
        msys = Path(r"C:\msys64\mingw64\bin")
        if msys.is_dir():
            return str(msys)
    return None


WEASYPRINT_DLL_DIR = os.environ.get("WEASYPRINT_DLL_DIR") or _default_dll_dir()


# --------------------------------------------------------------------- helpers

def original_name(path) -> str:
    """Name the user gave to an uploaded PDF, without the date added to keep it unique
    (`order__20260714_093000.pdf` -> `order.pdf`)."""
    return re.sub(r"__\d{8}_\d{6}(?=\.pdf$)", "", Path(path).name)


def portable(path):
    """Path as written in a JSON file: relative to the root, with forward
    slashes, so that a result produced on Windows can be read elsewhere."""
    p = Path(path)
    p = p if p.is_absolute() else (ROOT / p)
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return p.resolve().as_posix()


def require_env(name: str, hint: str = "") -> str:
    """Value of a required environment variable, or an explicit error."""
    value = os.environ.get(name)
    if not value:
        raise MissingConfigError(f"Set {name} in .env or in the environment"
                                 + (f" ({hint})" if hint else ""))
    return value


def database_configured() -> bool:
    return bool(os.environ.get("DATABASE_URL"))
