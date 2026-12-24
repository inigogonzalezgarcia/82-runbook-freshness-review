"""Command line: `demo` writes the fictional Fourth Coffee data to sample_data/ and builds the outputs; `review` runs on
your own files."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import report, simulate
from .checks import pl, review, summary
from .model import load

OUTPUTS = ("report.html", "runbook-pack.md", "runbooks.csv", "services.csv", "to-write.csv", "review-calendar.csv", "links.csv", "findings.csv",
           "actions.csv")


def run(data: Path, out: Path, title: str | None = None) -> dict:
    d = load(data)
    rv = review(d)
    title = title or f"{d.settings.organisation} · Runbook freshness review"
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.html").write_text(report.render_html(d, rv, title), encoding="utf-8")
    (out / "runbook-pack.md").write_text(report.pack_md(d, rv, title), encoding="utf-8")
    report.write_csv(out / "runbooks.csv", rv.runbooks, ["id", "title", "service", "tier", "type", "status", "owner", "owner_status", "last_updated",
                                                         "last_reviewed", "last_tested", "used", "broken_links", "url", "findings"])
    report.write_csv(out / "services.csv", rv.services, ["service", "tier", "owner", "runbooks", "recovery", "incidents", "with_runbook", "minutes", "to_fix"])
    report.write_csv(out / "to-write.csv", rv.to_write, ["service", "tier", "write", "why", "owner", "incidents", "minutes", "last_incident"])
    report.write_csv(out / "review-calendar.csv", rv.calendar, ["due", "id", "title", "service", "tier", "reviewer", "last_seen", "why"])
    report.write_csv(out / "links.csv", rv.links, ["runbook", "title", "tier", "owner", "target"])
    report.write_findings(rv, out / "findings.csv")
    report.write_actions(rv, out / "actions.csv")
    return summary(d, rv)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="runbookreview", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    dm = sub.add_parser("demo", help="write the fictional data to sample_data/ and build the outputs")
    dm.add_argument("--data", type=Path, default=Path("sample_data"))
    dm.add_argument("--out", type=Path, default=Path("output"))
    rv = sub.add_parser("review", help="build the outputs from your own files")
    rv.add_argument("data", type=Path, help="folder with runbooks.csv, and optionally services.csv, incidents.csv, changes.csv, links.csv, retired.csv "
                    "and settings.json")
    rv.add_argument("--out", type=Path, default=Path("output"))
    rv.add_argument("--title", help="title of the report and the pack")
    a = p.parse_args(argv)
    try:
        if a.cmd == "demo":
            simulate.write(a.data)
            sm = run(a.data, a.out)
        else:
            sm = run(a.data, a.out, a.title)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"{sm['status']}: {sm['score']} % of the runbooks with nothing to fix ({sm['clean']} of {sm['items']}), {sm['covered']} of {sm['services']} services "
          f"with a runbook, {sm['missing']} to write, {sm['failed']} that did not work, {sm['changed']} behind a change, {sm['orphans']} with nobody to answer, "
          f"{pl(sm['broken'], 'broken link')}, {sm['red']} red and {sm['amber']} amber findings, {pl(sm['decisions'], 'decision')}")
    print(f"outputs in {a.out}/: {', '.join(OUTPUTS)}")
    return 0
