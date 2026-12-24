import csv
import importlib.util
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from runbookreview import simulate
from runbookreview.checks import review
from runbookreview.cli import main, run
from runbookreview.model import broken, kind, load, outcome, person, section, state

RB = ["ID", "Title", "Service", "Type", "Owner", "OwnerStatus", "Status", "LastUpdated", "LastReviewed", "LastTested", "Sections", "Systems", "HasSecret"]


def _csv(path: Path, head: list[str], rows: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def book(**kw) -> dict:
    r = {"ID": "R1", "Title": "Restart the shop", "Service": "Shop", "Type": "Incident", "Owner": "Web team", "OwnerStatus": "Active", "Status": "Current",
         "LastUpdated": "2026-11-02", "LastReviewed": "", "LastTested": "", "Sections": "Steps;Verify;Rollback;Escalation", "Systems": "", "HasSecret": "No"}
    r.update(kw)
    return r


def write(tmp: Path, books=None, services=None, incidents=(), changes=(), links=(), retired=(), settings=None) -> Path:
    _csv(tmp / "runbooks.csv", RB, [[r[k] for k in RB] for r in (books or [book()])])
    _csv(tmp / "services.csv", ["Service", "Tier", "Owner", "NeedsRecovery"], services or [("Shop", 1, "Web team", "No")])
    _csv(tmp / "incidents.csv", ["Opened", "Incident", "Service", "Priority", "Runbook", "Result", "Minutes"], incidents)
    _csv(tmp / "changes.csv", ["Date", "Change", "Service", "Title", "AffectsRunbooks"], changes)
    _csv(tmp / "links.csv", ["Runbook", "Target", "Status"], links)
    _csv(tmp / "retired.csv", ["System", "Retired"], retired)
    st = {"organisation": "Test", "review": "2026-12-24 09:00", "holidays": ["2026-12-25"]}
    st.update(settings or {})
    (tmp / "settings.json").write_text(json.dumps(st), encoding="utf-8")
    return tmp


def by(rv) -> dict:
    return {f.code: f for f in rv.findings}


def test_parsing():
    assert kind("DR runbook") == "recovery" and kind("Troubleshooting") == "incident" and kind("Patching") == "maintenance"
    assert state("Draft") == "draft" and state("Archived") == "archived" and state("") == "current"
    assert person("Left") == "left" and person("inactive") == "left" and person("Active") == "active"
    assert outcome("Worked") == "worked" and outcome("Did not work") == "failed" and outcome("Worked in part") == "partly" and outcome("") == ""
    assert section("How to roll back") == "rollback" and section("Check it worked") == "verify" and section("Who to call") == "escalation"
    assert broken("404") and broken("unreachable") and not broken("200") and not broken("403") and not broken("")


def test_a_good_runbook_has_no_findings(tmp_path):
    rv = review(load(write(tmp_path)))
    assert rv.findings == [] and rv.score == 100.0 and rv.status == "GREEN"


def test_services_with_no_runbook(tmp_path):
    inc = [(f"2026-12-0{n} 10:00", f"I{n}", "Boards", "P3", "", "", 40) for n in (1, 2, 3)] + [("2026-12-05 10:00", "I9", "Clock", "P3", "", "", 40)]
    rv = review(load(write(tmp_path, services=[("Shop", 1, "Web team", "Yes"), ("Orders", 1, "", "No"), ("Boards", 3, "Retail", "No"), ("Clock", 3, "HR", "No")],
                           incidents=inc)))
    got = {(f.code, f.subject): f.severity for f in rv.findings}
    assert got == {("NO-RUNBOOK", "Orders"): "RED", ("NO-RUNBOOK", "Boards"): "AMBER", ("NO-RECOVERY", "Shop"): "RED"}
    assert [r["service"] for r in rv.to_write] == ["Orders", "Shop", "Boards"] and rv.to_write[2]["minutes"] == "120"
    assert rv.score == 100.0 and rv.status == "RED"


def test_a_runbook_that_did_not_work_until_it_is_corrected(tmp_path):
    inc = [("2026-12-12 11:52", "I1", "Shop", "P1", "R1", "Did not work", 94)]
    f = by(review(load(write(tmp_path, incidents=inc))))["DID-NOT-WORK"]
    assert f.severity == "RED" and "Sat 12 Dec" in f.text and "94 minutes" in f.text
    assert by(review(load(write(tmp_path, [book(LastUpdated="2026-12-14")], incidents=inc)))) == {}
    part = [("2026-12-12 11:52", "I1", "Shop", "P1", "Restart the shop", "Worked in part", 30)]           # by title as well as by id
    assert by(review(load(write(tmp_path, incidents=part))))["DID-NOT-WORK"].severity == "AMBER"


def test_changes_and_retired_systems(tmp_path):
    ch = [("2026-11-20", "C1", "Shop", "New web server", "Yes"), ("2026-12-01", "C2", "Shop", "Prices", "No")]
    got = by(review(load(write(tmp_path, [book(Systems="WEB-01;WEB-02")], changes=ch, retired=[("web-01", "2026-11-20")]))))
    assert "C1 on 20 Nov 2026" in got["CHANGED-SINCE"].text and "WEB-02" not in got["RETIRED-SYSTEM"].text and got["RETIRED-SYSTEM"].severity == "RED"
    assert by(review(load(write(tmp_path, [book(LastReviewed="2026-11-25")], changes=ch)))) == {}


def test_review_dates_by_tier(tmp_path):
    books = [book(ID="A", Title="a", LastUpdated="2026-05-01"), book(ID="B", Title="b", Service="Wiki", LastUpdated="2026-05-01"),
             book(ID="C", Title="c", LastUpdated="", Type="Recovery", LastTested="2025-01-10")]
    rv = review(load(write(tmp_path, books, services=[("Shop", 1, "Web team", "Yes"), ("Wiki", 2, "Docs", "No")])))
    got = by(rv)
    assert "2 runbooks of tier 1" in got["NOT-REVIEWED"].text and "never" in got["NOT-REVIEWED"].text and "Jan 2025" in got["NOT-REHEARSED"].text
    assert {r["id"] for r in rv.calendar} == {"A", "C"} and all(r["reviewer"] == "Web team" for r in rv.calendar)


def test_owners(tmp_path):
    books = [book(ID="A", Title="a", Owner="Ana", OwnerStatus="Left"), book(ID="B", Title="b", Owner="", OwnerStatus="")]
    got = by(review(load(write(tmp_path, books))))
    assert got["OWNER-LEFT"].severity == "RED" and got["OWNER-LEFT"].subject == "Ana" and "1 runbook with no owner" in got["NO-OWNER"].text


def test_the_page(tmp_path):
    books = [book(HasSecret="Yes", Sections="Steps;Escalation"), book(ID="R2"), book(ID="R3", Title="Notes", Status="Draft", LastUpdated="2026-06-01"),
             book(ID="R4", Title="Old", Status="Archived", HasSecret="Yes", LastUpdated="2020-01-01")]
    rv = review(load(write(tmp_path, books, links=[("R1", "http://old/1", "404"), ("R1", "http://new/1", "200"), ("R4", "http://old/2", "404")])))
    got = by(rv)
    assert set(got) == {"SECRET-IN-PAGE", "BROKEN-LINK", "MISSING-SECTION", "DUPLICATE", "OLD-DRAFT"}
    assert got["SECRET-IN-PAGE"].due.date().isoformat() == "2026-12-24" and "1 broken link in 1 runbook" in got["BROKEN-LINK"].text
    assert "how to go back: 1" in got["MISSING-SECTION"].text and "who to call" not in got["MISSING-SECTION"].text
    assert rv.total == 2 and rv.score == 0.0


def test_due_dates_skip_holidays(tmp_path):
    f = by(review(load(write(tmp_path, [book(Systems="WEB-01")], retired=[("WEB-01", "")], settings={"holidays": ["2026-12-29", "2026-12-30"]}))))
    assert f["RETIRED-SYSTEM"].due.date().isoformat() == "2026-12-31"


def test_other_column_names_and_only_the_runbooks(tmp_path):
    (tmp_path / "runbooks.csv").write_text("Page ID;Name;Application;PageOwner;AccountStatus;Modified\n7;Shop down;Shop;Ana;active;02/11/2026\n",
                                           encoding="utf-8")
    d = load(tmp_path)
    d.settings.review = d.settings.review.replace(year=2026, month=12, day=24)
    r = d.runbooks[0]
    assert (r.id, r.title, r.service, r.owner, r.owner_status, r.sections) == ("7", "Shop down", "Shop", "Ana", "active", None)
    assert review(d).findings == []


def test_the_confluence_exporter(tmp_path, monkeypatch):
    body = ("<h2>Steps</h2><p>Restart WEB-01</p><ac:structured-macro><ac:plain-text-body><![CDATA[net use /user:adm\npassword: Hunter2Hunter2 > x]]>"
            "</ac:plain-text-body></ac:structured-macro><h2>Verify</h2><p><a href=\"http://127.0.0.1:9/x\">old</a></p>"
            "<ac:link><ri:page ri:content-title=\"Gone\" /></ac:link>")
    page = {"id": "7", "title": "Shop down", "ownerId": "u1", "version": {"createdAt": "2026-11-02T10:00:00.000Z"}, "body": {"storage": {"value": body}},
            "_links": {"webui": "/spaces/OPS/pages/7"}}
    asked = []

    class Fake(BaseHTTPRequestHandler):
        def _send(self, obj):
            asked.append((self.command, self.path))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(obj).encode())

        def do_GET(self):
            if "/spaces?" in self.path:
                self._send({"results": [{"id": "1"}]})
            elif "cursor=2" in self.path:
                self._send({"results": [dict(page, id="8", title="Clean", ownerId="u2", body={"storage": {"value": "<p>password: see the vault</p>"}})]})
            else:
                self._send({"results": [page], "_links": {"next": "/wiki/api/v2/spaces/1/pages?cursor=2"}})

        def do_POST(self):
            self._send({"results": [{"accountId": "u1", "displayName": "Ana", "accountStatus": "inactive"},
                                    {"accountId": "u2", "displayName": "Luis", "accountStatus": "active"}]})

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    spec = importlib.util.spec_from_file_location("exp", Path(__file__).parents[1] / "scripts" / "export_confluence.py")
    exp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(exp)
    monkeypatch.setenv("CONFLUENCE_URL", f"http://127.0.0.1:{srv.server_port}")
    monkeypatch.setenv("CONFLUENCE_USER", "me")
    monkeypatch.setenv("CONFLUENCE_TOKEN", "t")
    _csv(tmp_path / "retired.csv", ["System", "Retired"], [("WEB-01", "2026-11-20"), ("WEB", "")])
    assert exp.main(["--space", "OPS", "--retired", str(tmp_path / "retired.csv"), "--check-links", "--out", str(tmp_path)]) == 0
    srv.shutdown()
    a, b = load(tmp_path).runbooks
    assert (a.owner, a.owner_status, a.systems, a.secret, a.sections, a.updated.isoformat()) == ("Ana", "left", ["WEB-01"], True, {"steps", "verify"},
                                                                                                 "2026-11-02")
    assert (b.owner_status, b.secret) == ("active", False)
    assert "Hunter2" not in "".join(f.read_text(encoding="utf-8") for f in tmp_path.glob("*.csv"))
    assert [(x.target, x.broken) for x in load(tmp_path).links] == [("http://127.0.0.1:9/x", True), ("Gone", False)]
    assert {m for m, p in asked if "users-bulk" not in p} == {"GET"}


def test_demo_end_to_end(tmp_path):
    simulate.write(tmp_path / "data")
    sm = run(tmp_path / "data", tmp_path / "out")
    assert (sm["status"], sm["score"], sm["clean"], sm["items"], sm["services"], sm["covered"], sm["incidents"]) == ("RED", 69.0, 40, 58, 24, 22, 36)
    assert (sm["missing"], sm["failed"], sm["changed"], sm["orphans"], sm["broken"], sm["red"], sm["amber"], sm["decisions"]) == (3, 4, 12, 9, 15, 9, 20, 6)
    for f in ("report.html", "runbook-pack.md", "runbooks.csv", "services.csv", "to-write.csv", "review-calendar.csv", "links.csv", "findings.csv",
              "actions.csv"):
        assert (tmp_path / "out" / f).stat().st_size > 100
    assert main(["review", str(tmp_path / "data"), "--out", str(tmp_path / "o2")]) == 0
    assert main(["review", str(tmp_path / "missing")]) == 2


def test_demo_is_deterministic(tmp_path):
    simulate.write(tmp_path / "a")
    simulate.write(tmp_path / "b")
    for f in ("runbooks.csv", "services.csv", "incidents.csv", "changes.csv", "links.csv", "retired.csv", "settings.json"):
        assert (tmp_path / "a" / f).read_bytes() == (tmp_path / "b" / f).read_bytes()
