"""Command line of the project.

    concordance run [pdf ...]            full pipeline L0 -> L9 (calls the model)
    concordance compare [folder ...]     replay L6 -> L8, without the model
    concordance report [folder ...]      replay L9 (PDF report), without the model
    concordance revise folder [json]     replay L8 with the operator's revisions
    concordance history [id]             saved analyses
    concordance create-user NAME EMAIL   create a user account
    concordance serve                    start the web application

Same as `python -m concordance <command>`.
"""

import argparse
import json
import sys
from getpass import getpass
from pathlib import Path

from concordance import __version__, config


def _print_summary(summary: dict) -> None:
    print(f"  {summary['status']}  ({summary['pages']} pages)")
    for d in summary["documents"]:
        print(f"    {d['type']}: {d['verdict']} (confidence {d['confidence']})")
    c = summary.get("comparison")
    if c:
        print(f"    comparison: {c['matches']}/{c['products']} match, "
              f"{c['mismatches']} mismatch(es), {c['ambiguous']} ambiguous")
    if summary.get("report"):
        print(f"    report: {summary['report']}")
    elif summary.get("report_error"):
        print(f"    ! report not generated: {summary['report_error']}")
    if summary.get("analysis_id"):
        print(f"    saved in the database as analysis {summary['analysis_id']}")
    for e in summary["errors"]:
        print(f"  ! {e}")


def cmd_run(args) -> int:
    from concordance import pipeline

    pdfs = [Path(p) for p in args.pdf] or sorted(config.SAMPLES_DIR.glob("*.pdf"))
    if not pdfs:
        print(f"No PDF to process (folder {config.SAMPLES_DIR}).", file=sys.stderr)
        return 1

    persist = not args.no_db
    if persist and not config.database_configured():
        print("DATABASE_URL not set: the analysis is not saved in the database "
              "(use --no-db to hide this message).", file=sys.stderr)
        persist = False

    client = pipeline.make_client()
    schemas = pipeline.load_schemas()
    failures = 0
    for pdf in pdfs:
        print(f"-> {pdf.name}")
        try:
            summary = pipeline.process_pdf(client, pdf, schemas, persist=persist)
        except Exception as exc:
            failures += 1
            print(f"  FAILED: {exc}")
            continue
        _print_summary(summary)
    return 1 if failures else 0


def cmd_compare(args) -> int:
    from concordance import replay
    replay.compare_all(args.folder)
    return 0


def cmd_report(args) -> int:
    from concordance import replay
    replay.report_all(args.folder)
    return 0


def cmd_revise(args) -> int:
    from concordance import replay

    folder = config.OUTPUTS_DIR / args.folder
    if not folder.is_dir():
        print(f"folder not found: {folder}", file=sys.stderr)
        return 2
    revisions = None
    if args.revisions:
        revisions = json.loads(Path(args.revisions).read_text(encoding="utf-8"))
    return replay.revise_folder(folder, revisions)


def cmd_history(args) -> int:
    from concordance import history
    history.main(args.id)
    return 0


def cmd_create_user(args) -> int:
    from concordance import accounts

    # The password is typed, never passed as an argument: it would stay in the
    # shell history.
    password = getpass("Password: ")
    if password != getpass("Confirm: "):
        print("The two passwords are different.", file=sys.stderr)
        return 1
    try:
        accounts.create_user(args.name, args.email, password, args.role)
    except accounts.AccountError as exc:
        print(exc, file=sys.stderr)
        return 1
    print(f"User created: {args.name} <{args.email}> ({args.role})")
    return 0


def cmd_serve(args) -> int:
    import uvicorn
    uvicorn.run("concordance.webapp.main:app", host=args.host, port=args.port,
                reload=args.reload)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="concordance",
        description="Automatic check of purchase orders, delivery notes and invoices.")
    parser.add_argument("--version", action="version", version=f"concordance {__version__}")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")

    p = sub.add_parser("run", help="process PDFs (pipeline L0 to L9, calls the model)")
    p.add_argument("pdf", nargs="*", help="PDFs to process (default: samples/*.pdf)")
    p.add_argument("--no-db", action="store_true",
                   help="do not save the analysis in the database")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("compare", help="replay L6 to L8 on existing extractions")
    p.add_argument("folder", nargs="*", help="folders of data/outputs/ (default: all)")
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser("report", help="generate the PDF reports again (L9)")
    p.add_argument("folder", nargs="*", help="folders of data/outputs/ (default: all)")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("revise", help="replay the comparison with the operator's revisions")
    p.add_argument("folder", help="folder of data/outputs/")
    p.add_argument("revisions", nargs="?",
                   help="JSON file of revisions (without it: list the lines)")
    p.set_defaults(func=cmd_revise)

    p = sub.add_parser("history", help="list the analyses saved in the database")
    p.add_argument("id", nargs="?", type=int, help="show one analysis in detail")
    p.set_defaults(func=cmd_history)

    p = sub.add_parser("create-user", help="create a user account")
    p.add_argument("name")
    p.add_argument("email")
    p.add_argument("--role", default="user")
    p.set_defaults(func=cmd_create_user)

    p = sub.add_parser("serve", help="start the web application")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--reload", action="store_true", help="reload on change (development)")
    p.set_defaults(func=cmd_serve)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except config.MissingConfigError as exc:
        print(f"Missing configuration: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
