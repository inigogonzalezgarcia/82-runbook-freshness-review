"""Outputs: report.html (score and tiles, decisions, every finding by area, the services and the runbooks to act on),
runbook-pack.md (one page for the review) and the CSVs: runbooks, services, to-write, review-calendar, links, findings and
actions."""
from __future__ import annotations

import csv
import html
from pathlib import Path

from .checks import AREAS, Review, pl, summary
from .model import FILES, Data

e = html.escape


def write_csv(path: Path, rows: list[dict], header: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows([{k: ("" if r.get(k) is None else r.get(k)) for k in header} for r in rows])


def _when(x) -> str:
    return "" if not x else f"{x:%a %d %b %Y}"


def write_findings(rv: Review, path: Path) -> None:
    write_csv(path, [{"severity": f.severity, "area": AREAS[f.area], "code": f.code, "subject": f.subject, "finding": f.text, "owner": f.owner,
                      "due": f.due.strftime("%Y-%m-%d") if f.due else "", "action": f.action} for f in rv.findings],
              ["severity", "area", "code", "subject", "finding", "owner", "due", "action"])


def write_actions(rv: Review, path: Path) -> None:
    write_csv(path, [{"ref": f"A{n:03d}", "severity": f.severity, "action": f.action, "subject": f.subject, "owner": f.owner,
                      "due": f.due.strftime("%Y-%m-%d") if f.due else "", "done": ""} for n, f in enumerate(rv.findings, 1)],
              ["ref", "severity", "action", "subject", "owner", "due", "done"])


def _trend(d: Data, rv: Review) -> str:
    p = d.settings.previous_score
    if p is None:
        return ""
    diff = round(rv.score - p, 1)
    return f"{'+' if diff >= 0 else ''}{diff} points on the last review ({p} %)"


def pack_md(d: Data, rv: Review, title: str) -> str:
    s, sm = d.settings, summary(d, rv)
    out = [f"# {title}", "", f"Review of {s.review:%a %d %b %Y %H:%M} · {pl(sm['items'], 'current runbook')} · {pl(sm['services'], 'service')} "
           f"({sm['tier1']} tier 1) · {pl(sm['incidents'], 'incident')} in {s.incident_days} days", "",
           f"**Result: {rv.status}** · runbooks with nothing to fix **{rv.score} %** ({sm['clean']} of {sm['items']})"
           + (f" · {_trend(d, rv)}" if _trend(d, rv) else ""), "", "## Decisions", ""]
    out += [f"{n}. **{x['decision']}** — {x['detail']} · {x['owner']} · by {_when(x['due'])}" for n, x in enumerate(rv.decisions, 1)] or ["None this time."]
    out += ["", "## Red findings", ""]
    out += [f"- **{f.code}** · {f.text} → {f.action} · {f.owner} · by {_when(f.due)}" for f in rv.findings if f.severity == "RED"] or ["None."]
    out += ["", "## Amber findings", ""]
    out += [f"- **{f.code}** · {f.text}" for f in rv.findings if f.severity == "AMBER"] or ["None."]
    out += ["", "## What to write, in this order", ""]
    out += [f"{n}. {x['service']} (tier {x['tier']}): {x['write']} · {x['why']} · {x['owner']}" for n, x in enumerate(rv.to_write, 1)] or ["Nothing."]
    out += ["", "## Services", "", "| Service | Tier | Runbooks | Recovery | Incidents | With a runbook | Minutes | To fix |", "|---|---:|---:|---|---:|---:|---:|---:|"]
    out += [f"| {x['service']} | {x['tier']} | {x['runbooks']} | {x['recovery']} | {x['incidents']} | {x['with_runbook']} | {x['minutes']} | {x['to_fix']} |"
            for x in rv.services]
    out += ["", "## Headlines", "", f"- {sm['covered']} of {sm['services']} services have at least one current runbook.",
            f"- {sm['with_runbook']} of {sm['incidents']} incidents were worked with a runbook; {pl(sm['failed'], 'runbook')} failed in whole or in part and "
            "nobody has corrected " + ("it." if sm["failed"] == 1 else "them."),
            f"- {pl(sm['changed'], 'runbook')} not reviewed since the service changed; {pl(sm['orphans'], 'runbook')} with nobody to answer for them."]
    if sm["mins_worked"] and sm["mins_none"]:
        out.append(f"- Average time to restore: {sm['mins_worked']} minutes when a runbook worked, {sm['mins_none']} with none. Different incidents, so a hint, "
                   "not a proof.")
    out += [f"- {sm['red']} red and {sm['amber']} amber findings, {pl(sm['decisions'], 'decision')}."]
    out += ["", "## Sources", ""] + [f"- {FILES[k]} ({k}): {v} rows" for k, v in d.files.items()]
    out += ["", "## Notes", "", "- The score is the share of current runbooks with no finding; a service with no runbook sets the result but not the score.",
            "- Every runbook: runbooks.csv; who reviews what and when: review-calendar.csv; every finding and action: findings.csv and actions.csv.", ""]
    return "\n".join(out)


CSS = """
:root{--bg:#f2eee6;--card:#fbf8f3;--ink:#0e1a24;--muted:#5d6670;--line:#e2dccf;--ok:#1e7a4c;--warn:#a46200;--bad:#b42318;--track:#e8e2d6}
@media (prefers-color-scheme:dark){:root{--bg:#0e1a24;--card:#142331;--ink:#f2eee6;--muted:#a9b3bb;--line:#24364a;--ok:#4cc38a;
--warn:#f0a83a;--bad:#f2685c;--track:#2b333b}}
*{box-sizing:border-box}body{border-top:4px solid #c4672b}h1{font-weight:800;letter-spacing:-.025em;text-transform:uppercase;line-height:1.05}h1::before{content:"IGG · IT Ops toolkit";display:block;font:600 11px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;letter-spacing:.14em;text-transform:uppercase;color:#c4672b;margin-bottom:10px}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:1100px;margin:0 auto;padding:28px 18px 60px}h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:34px 0 12px}
.muted{color:var(--muted)}.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-top:20px}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px}.tile b{display:block;font-size:24px;white-space:nowrap}
.overall{display:inline-block;margin-top:14px;padding:6px 14px;border-radius:99px;font-weight:700;border:2px solid currentColor}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--muted)}tr:last-child td{border-bottom:0}.wrap{overflow-x:auto}
.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.pill{display:inline-block;white-space:nowrap;padding:1px 8px;border-radius:99px;font-size:12px;font-weight:600;border:1px solid currentColor}
.red{color:var(--bad)}.amber{color:var(--warn)}.green{color:var(--ok)}.grey{color:var(--muted)}td.fix{font-size:13px;color:var(--muted);min-width:200px;max-width:340px}
.bar{display:inline-block;width:90px;height:8px;border-radius:4px;background:var(--track);vertical-align:middle;margin-right:8px;overflow:hidden}
.code{white-space:nowrap;font-size:13px}.subj{min-width:110px;overflow-wrap:normal;white-space:nowrap}.bar i{display:block;height:100%}.brk{overflow-wrap:anywhere;word-break:break-word}footer{margin-top:40px;font-size:13px}
"""


COLOUR = {"RED": "red", "AMBER": "amber", "GREEN": "green", "yes": "green", "no": "red", "left": "red", "draft": "amber"}


def _codes(x: str) -> str:
    return " ".join(f"<span class='code'>{e(c)}</span>" for c in x.split())


def _pill(x: str) -> str:
    return f"<span class='pill {COLOUR.get(x, 'grey')}'>{e(x)}</span>"


def _table(head: list[str], rows: list[str], empty: str = "Nothing to show.") -> str:
    if not rows:
        rows = [f"<tr><td colspan='{len(head)}'>{e(empty)}</td></tr>"]
    return "<div class='wrap'><table><tr>" + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr>" + "".join(rows) + "</table></div>"


def render_html(d: Data, rv: Review, title: str) -> str:
    s, sm = d.settings, summary(d, rv)
    h = ["<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
         f"<title>{e(title)}</title><style>{CSS}</style></head><body><main>",
         f"<h1>{e(title)}</h1><p class='muted'>Review of {s.review:%a %d %b %Y %H:%M} · " + ", ".join(f"{FILES[k]} ({v})" for k, v in d.files.items())
         + "</p>", f"<span class='overall {rv.status.lower()}'>{rv.status} · {rv.score} % of the runbooks with nothing to fix</span>"
         + (f" <span class='muted'>{e(_trend(d, rv))}</span>" if _trend(d, rv) else ""), "<div class='tiles'>"]
    tiles = [("Current runbooks", sm["items"]), ("Nothing to fix", f"{sm['clean']} of {sm['items']}"), ("Services covered", f"{sm['covered']} of {sm['services']}"),
             ("To write", sm["missing"]), ("Did not work", sm["failed"]), ("Behind a change", sm["changed"]), ("Nobody answers", sm["orphans"]),
             ("Broken links", sm["broken"]), ("Red / amber", f"{sm['red']} / {sm['amber']}"), ("Decisions", sm["decisions"])]
    h += [f"<div class='tile'><span class='muted'>{e(k)}</span><b>{e(str(v))}</b></div>" for k, v in tiles] + ["</div>"]
    h.append("<h2>Decisions</h2>")
    h.append(_table(["Decision", "Detail", "Owner", "Due"], [f"<tr><td><b>{e(x['decision'])}</b></td><td class='brk'>{e(x['detail'])}</td>"
                    f"<td>{e(x['owner'])}</td><td class='num'>{e(_when(x['due']))}</td></tr>" for x in rv.decisions], "No decisions this time."))
    for area, label in AREAS.items():
        fs = [f for f in rv.findings if f.area == area]
        h.append(f"<h2>{e(label)} <span class='muted'>({len(fs)})</span></h2>")
        h.append(_table(["", "Code", "Finding", "Action", "Owner", "Due"], [f"<tr><td>{_pill(f.severity)}</td><td class='code'>{e(f.code)}</td>"
                        f"<td class='brk'>{e(f.text)}</td><td class='fix'>{e(f.action)}</td><td>{e(f.owner)}</td>"
                        f"<td class='num'>{e(_when(f.due))}</td></tr>" for f in fs], "Nothing to report."))
    h.append("<h2>Services</h2>")
    h.append(_table(["Service", "Runbooks", "Recovery", "Incidents", "With a runbook", "Minutes to restore", "To fix"],
                    [f"<tr><td class='subj'><b>{e(x['service'])}</b><br><span class='muted'>tier {x['tier']} · {e(x['owner'])}</span></td>"
                     f"<td class='num'>{x['runbooks']}</td><td>{_pill(x['recovery']) if x['recovery'] else ''}</td><td class='num'>{x['incidents']}</td>"
                     f"<td class='num'>{x['with_runbook']}</td><td class='num'>{x['minutes']}</td><td class='num'>{x['to_fix']}</td></tr>" for x in rv.services]))
    act = [r for r in rv.runbooks if r["findings"]]
    h.append(f"<h2>Runbooks to act on <span class='muted'>({sum(1 for r in act if r['status'] == 'current')} of {rv.total})</span></h2>")
    h.append(_table(["Runbook", "Service", "Owner", "Updated", "Reviewed", "Used", "Findings"],
                    [f"<tr><td class='brk'><b>{e(r['title'])}</b><br><span class='muted'>{e(r['id'])} · {e(r['type'])}</span></td><td>{e(r['service'])}<br>"
                     f"<span class='muted'>tier {r['tier']}</span></td><td>{e(r['owner']) or 'nobody'}{' ' + _pill('left') if r['owner_status'] == 'left' else ''}"
                     f"</td><td class='num'>{e(r['last_updated'])}</td><td class='num'>{e(r['last_reviewed'])}</td><td class='num'>{r['used']}</td>"
                     f"<td>{_codes(r['findings'])}</td></tr>" for r in act]))
    h.append("<p class='muted'>Every runbook is in runbooks.csv, what to write is in to-write.csv and who reviews what, week by week, in "
             "review-calendar.csv.</p>")
    h.append("<footer class='muted'>Read from the wiki's export (pages, owners, dates, links), the incidents with the runbook used, the changes and the list "
             "of retired systems. The limits and the owners are this organisation's own (settings.json).</footer></main></body></html>")
    return "\n".join(h)
