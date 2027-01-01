"""Saved analyses on the command line.

    concordance history           list every analysis
    concordance history 3         details of analysis 3
"""

from sqlalchemy import select

from concordance.db import Analysis, new_session


def list_analyses(session):
    rows = session.scalars(select(Analysis).order_by(Analysis.analysis_id)).all()
    if not rows:
        print("No saved analysis.")
        return
    print(f"{'id':>3}  {'date':<16}  {'status':<14}  {'conf':>5}  file")
    for a in rows:
        conf = f"{a.confidence:.2f}" if a.confidence is not None else "  —"
        print(f"{a.analysis_id:>3}  {a.created_at:%Y-%m-%d %H:%M}  "
              f"{a.status:<14}  {conf:>5}  {a.file_name}")


def show_analysis(session, analysis_id: int):
    a = session.get(Analysis, analysis_id)
    if a is None:
        print(f"Analysis {analysis_id} not found.")
        return
    print(f"Analysis {a.analysis_id} — {a.file_name}")
    print(f"  date: {a.created_at:%Y-%m-%d %H:%M}   status: {a.status}   "
          f"pages: {a.page_count}")
    for d in a.documents:
        print(f"  {d.document_type}  no. {d.number or '—'}  dated {d.document_date or '—'}  "
              f"supplier: {d.supplier or '—'}  "
              f"verdict: {d.verdict} ({d.confidence})  "
              f"[{len(d.lines)} line(s)]")
    if a.results:
        print("  Comparison:")
        for r in a.results:
            print(f"    {r.status:<15} {r.reference or '—':<15} {r.description or ''}")
    if a.report:
        print(f"  Report: {a.report.file_path}  "
              f"({a.report.match_count} match, {a.report.mismatch_count} mismatch, "
              f"{a.report.ambiguous_count} ambiguous)")
    for e in a.errors or []:
        print(f"  ! {e}")


def main(analysis_id: int | None = None) -> None:
    with new_session() as session:
        if analysis_id is not None:
            show_analysis(session, analysis_id)
        else:
            list_analyses(session)
