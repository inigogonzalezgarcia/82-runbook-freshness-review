"""Fictional demo data: Fourth Coffee, a made-up coffee roaster with 58 cafés in Spain and Portugal, a head office in
Madrid and a roastery in Getafe, reviewing its runbooks on Thursday 24 December 2026 at 09:00. The people, the systems
and the figures are invented, and the problems are placed on purpose. Nothing is random: the files are always the same."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timedelta
from pathlib import Path

REVIEW = datetime(2026, 12, 24, 9, 0)
WIKI = "https://fourth-coffee.example/wiki/pages/"
ALL = "When to use it;Steps;Verify;Rollback;Escalation"

# name, tier, owner, in the recovery plan
SERVICES = [
    ("Card payments", 1, "Payments team", "Yes"), ("Café tills", 1, "Retail systems", "Yes"), ("Online orders", 1, "Digital team", "Yes"),
    ("Sign-in and identity", 1, "Identity team", "Yes"), ("ERP and finance", 1, "Business applications", "Yes"), ("Café network", 1, "Network team", "No"),
    ("Loyalty app", 2, "Digital team", "No"), ("Roastery production system", 2, "Plant IT", "Yes"), ("Warehouse and deliveries", 2, "Business applications", "No"),
    ("Email and Teams", 2, "Workplace team", "No"), ("File shares", 2, "Infrastructure team", "Yes"), ("Backup", 2, "Infrastructure team", "Yes"),
    ("Virtual servers", 2, "Infrastructure team", "Yes"), ("VPN", 2, "Network team", "No"), ("Monitoring", 2, "IT operations", "No"),
    ("Laptops", 2, "Workplace team", "No"), ("Label printers", 3, "Workplace team", "No"), ("Training portal", 3, "Business applications", "No"),
    ("Meeting rooms", 3, "Workplace team", "No"), ("Time clocks", 3, "Business applications", "No"), ("Digital menu boards", 3, "Retail systems", "No"),
    ("Stock counting app", 3, "Retail systems", "No"), ("Expense tool", 3, "Business applications", "No"), ("Visitor Wi-Fi", 3, "Network team", "No"),
]

# title, service, type, owner, last updated, last reviewed, extra
A, P = "2026-10-06", "2026-11-17"          # an update and a review of this autumn
RUNBOOKS = [
    ("Card payments down in every café", "Card payments", "Incident", "R. Salcedo", "2026-01-20", "", {"left": 1, "systems": "PAYGW-01;PAYGW-DB", "links": 3}),
    ("Card terminal offline in one café", "Card payments", "Incident", "Payments team", A, P, {}),
    ("Fail over the payments gateway", "Card payments", "Recovery", "R. Salcedo", "2026-02-11", "", {"left": 1, "tested": "2025-08-19", "systems": "PAYGW-01"}),
    ("Renew the payments gateway certificate", "Card payments", "Maintenance", "Payments team", A, "", {}),
    ("Till does not start", "Café tills", "Incident", "Retail systems", A, P, {}),
    ("Restore the tills database", "Café tills", "Recovery", "Retail systems", A, "", {"tested": "2025-10-07"}),
    ("Till without a network: sell offline", "Café tills", "Incident", "Retail systems", A, P, {}),
    ("Local administrator of a till", "Café tills", "Access", "M. Aguado", "2025-11-12", "2026-08-04", {"secret": 1}),
    ("Update the tills by region", "Café tills", "Maintenance", "Retail systems", A, "", {"sections": "Steps;Verify;Escalation"}),
    ("Domain controller does not answer", "Sign-in and identity", "Incident", "Identity team", A, P, {}),
    ("Recover Active Directory", "Sign-in and identity", "Recovery", "Identity team", A, P, {"tested": "2026-10-21"}),
    ("Break-glass sign-in to Microsoft 365", "Sign-in and identity", "Access", "Identity team", A, P, {}),
    ("Multi-factor sign-in down", "Sign-in and identity", "Incident", "Identity team", "2026-04-14", "", {}),
    ("Sync from Active Directory stopped", "Sign-in and identity", "Incident", "Identity team", A, P, {}),
    ("Month-end close stuck", "ERP and finance", "Incident", "Business applications", A, P, {}),
    ("ERP interfaces queue", "ERP and finance", "Incident", "T. Carmona", "2026-03-03", "", {"left": 1}),
    ("Release to the ERP", "ERP and finance", "Maintenance", "Business applications", A, "", {}),
    ("Café without Internet: 4G backup", "Café network", "Incident", "Network team", A, P, {}),
    ("Replace a café router", "Café network", "Maintenance", "Network team", "2026-05-19", "", {}),
    ("Core switch of the head office", "Café network", "Incident", "Network team", A, P, {}),
    ("Points not added in the loyalty app", "Loyalty app", "Incident", "Digital team", A, "", {}),
    ("Loyalty app: release and go back", "Loyalty app", "Maintenance", "Digital team", A, "", {}),
    ("Roaster does not receive the recipe", "Roastery production system", "Incident", "Plant IT", "2025-09-16", "", {"links": 2, "systems": "PLANT-SQL01"}),
    ("Recover the production system", "Roastery production system", "Recovery", "Plant IT", A, "", {"tested": "2026-06-03"}),
    ("Patch the plant servers", "Roastery production system", "Maintenance", "", "2025-10-28", "", {"sections": "Steps"}),
    ("Delivery notes not printed", "Warehouse and deliveries", "Incident", "T. Carmona", "2026-05-05", "", {"left": 1, "links": 1}),
    ("Handheld scanner without stock data", "Warehouse and deliveries", "Incident", "Business applications", A, "", {}),
    ("Load the carrier's rates", "Warehouse and deliveries", "Procedure", "Business applications", "2026-06-09", "", {}),
    ("Mail not arriving from outside", "Email and Teams", "Incident", "Workplace team", A, "", {}),
    ("Shared mailbox: create and hand over", "Email and Teams", "Access", "Workplace team", A, "", {}),
    ("Teams calls with no audio", "Email and Teams", "Incident", "Workplace team", A, "", {}),
    ("File server full", "File shares", "Incident", "Infrastructure team", A, "", {}),
    ("Restore a folder", "File shares", "Recovery", "Infrastructure team", A, P, {"tested": "2026-09-15"}),
    ("Give access to a folder", "File shares", "Access", "", "2026-02-24", "", {"links": 2}),
    ("Backup job failed", "Backup", "Incident", "Infrastructure team", A, P, {}),
    ("Restore a whole server", "Backup", "Recovery", "Infrastructure team", A, "", {"tested": "2026-09-15"}),
    ("Change the backup copy off site", "Backup", "Maintenance", "Infrastructure team", "2025-07-08", "", {"links": 1, "systems": "NAS-MAD-02"}),
    ("Host not responding", "Virtual servers", "Incident", "Infrastructure team", A, "", {}),
    ("Datastore almost full", "Virtual servers", "Incident", "Infrastructure team", A, "", {}),
    ("Move the servers to the second room", "Virtual servers", "Recovery", "Infrastructure team", A, "", {"tested": "2026-06-03"}),
    ("Patch the hosts", "Virtual servers", "Maintenance", "Infrastructure team", A, "", {}),
    ("VPN: a user cannot connect", "VPN", "Incident", "Network team", A, "", {"copy": 1}),
    ("VPN: a user cannot connect", "VPN", "Incident", "", "2025-04-02", "", {"copy": 1, "links": 3, "systems": "VPN-ASA-01"}),
    ("VPN concentrator down", "VPN", "Incident", "Network team", A, P, {}),
    ("Monitoring itself is down", "Monitoring", "Incident", "IT operations", A, "", {}),
    ("Add a server to monitoring", "Monitoring", "Procedure", "IT operations", A, "", {}),
    ("Silence alerts in a change", "Monitoring", "Procedure", "IT operations", A, "", {}),
    ("Prepare a laptop", "Laptops", "Procedure", "Workplace team", A, "", {}),
    ("Lost or stolen laptop", "Laptops", "Incident", "Workplace team", A, P, {}),
    ("Laptop asks for the recovery key", "Laptops", "Incident", "Workplace team", A, "", {}),
    ("Label printer prints blank", "Label printers", "Incident", "R. Salcedo", "2025-05-13", "", {"left": 1, "links": 1, "sections": "Steps;Escalation"}),
    ("Enrol a course in the training portal", "Training portal", "Procedure", "Business applications", "2026-01-15", "", {}),
    ("Meeting room with no video", "Meeting rooms", "Incident", "Workplace team", A, "", {}),
    ("Restart a meeting room", "Meeting rooms", "Incident", "Workplace team", A, "", {}),
    ("Time clock does not register", "Time clocks", "Incident", "", "2025-03-11", "", {"links": 2, "sections": "Steps"}),
    ("Stock count does not upload", "Stock counting app", "Incident", "Retail systems", A, "", {}),
    ("Expense report rejected by the ERP", "Expense tool", "Incident", "Business applications", "2026-04-21", "", {}),
    ("New code for the visitor Wi-Fi", "Visitor Wi-Fi", "Procedure", "Network team", A, "", {}),
]
OTHERS = [("Online orders: first notes", "Online orders", "Incident", "Digital team", "2026-08-25", "Draft"),
          ("Menu boards: who to call", "Digital menu boards", "Incident", "Retail systems", "2026-06-16", "Draft"),
          ("ERP recovery", "ERP and finance", "Recovery", "T. Carmona", "2026-02-02", "Draft"),
          ("Plant network diagram", "Roastery production system", "Procedure", "Plant IT", "2026-12-09", "Draft"),
          ("Fax gateway", "Email and Teams", "Incident", "Workplace team", "2021-05-04", "Archived"),
          ("Old payments terminal", "Card payments", "Incident", "R. Salcedo", "2022-02-15", "Archived")]
RETIRED = [("PAYGW-01", "2026-03-18"), ("NAS-MAD-02", "2026-04-30"), ("VPN-ASA-01", "2025-06-12"), ("FAX-01", "2021-06-01")]
CHANGES = [("2026-03-18", "CHG-2207", "Card payments", "New payments gateway, the old server retired"),
           ("2026-09-22", "CHG-2391", "Card payments", "Gateway update to the autumn release"),
           ("2026-07-07", "CHG-2318", "Sign-in and identity", "Number matching for multi-factor sign-in"),
           ("2026-06-23", "CHG-2302", "Café network", "New router model for the cafés"),
           ("2026-05-12", "CHG-2261", "ERP and finance", "Interfaces moved to the new integration server"),
           ("2026-07-21", "CHG-2333", "Warehouse and deliveries", "New carrier connected"),
           ("2026-02-17", "CHG-2168", "Roastery production system", "Production database moved to a new server"),
           ("2026-04-28", "CHG-2249", "File shares", "Access to folders by group only"),
           ("2026-04-30", "CHG-2252", "Backup", "Off-site copy to immutable storage"),
           ("2025-06-12", "CHG-1984", "VPN", "New VPN concentrator"), ("2026-06-02", "CHG-2284", "Laptops", "Windows 11 on every laptop"),
           ("2026-08-18", "CHG-2360", "Meeting rooms", "Room system update"), ("2026-12-01", "CHG-2455", "Café tills", "Christmas prices", "No")]
# days ago, hour, minute, service, priority, title of the runbook used, result, minutes to restore
INCIDENTS = [
    (12, 11, 52, "Card payments", "P1", "Card payments down in every café", "Did not work", 94),
    (47, 9, 5, "Card payments", "P2", "Card terminal offline in one café", "Worked", 21), (20, 16, 40, "Card payments", "P3", "Card terminal offline in one café", "Worked", 18),
    (80, 13, 15, "Card payments", "P3", "Card terminal offline in one café", "Worked", 25),
    (5, 12, 30, "Online orders", "P1", "", "", 71), (19, 20, 10, "Online orders", "P2", "", "", 66), (33, 13, 5, "Online orders", "P1", "", "", 118),
    (58, 9, 45, "Online orders", "P2", "", "", 52), (74, 21, 20, "Online orders", "P2", "", "", 83),
    (3, 8, 10, "Café tills", "P3", "Till does not start", "Worked", 16), (15, 7, 50, "Café tills", "P3", "Till does not start", "Worked", 19),
    (29, 10, 25, "Café tills", "P2", "Till without a network: sell offline", "Worked", 24), (61, 8, 5, "Café tills", "P3", "Till does not start", "Worked", 14),
    (40, 9, 0, "Sign-in and identity", "P2", "Multi-factor sign-in down", "Worked in part", 57),
    (68, 8, 35, "Sign-in and identity", "P2", "Sync from Active Directory stopped", "Worked", 28),
    (23, 18, 30, "ERP and finance", "P2", "ERP interfaces queue", "Worked in part", 63), (54, 19, 0, "ERP and finance", "P2", "Month-end close stuck", "Worked", 39),
    (9, 7, 40, "Café network", "P2", "Café without Internet: 4G backup", "Worked", 17), (36, 12, 0, "Café network", "P2", "Café without Internet: 4G backup", "Worked", 22),
    (66, 15, 30, "Café network", "P3", "Café without Internet: 4G backup", "Worked", 20),
    (26, 6, 45, "Roastery production system", "P2", "Roaster does not receive the recipe", "Did not work", 76),
    (17, 11, 10, "Warehouse and deliveries", "P3", "Delivery notes not printed", "Worked", 31), (44, 10, 0, "Warehouse and deliveries", "P3", "", "", 48),
    (6, 9, 30, "Digital menu boards", "P3", "", "", 55), (21, 9, 15, "Digital menu boards", "P3", "", "", 47), (41, 10, 40, "Digital menu boards", "P3", "", "", 62),
    (70, 9, 50, "Digital menu boards", "P3", "", "", 58),
    (13, 9, 20, "Email and Teams", "P3", "Mail not arriving from outside", "Worked", 26), (31, 11, 0, "File shares", "P3", "File server full", "Worked", 23),
    (38, 8, 0, "Backup", "P3", "Backup job failed", "Worked", 30), (50, 9, 10, "VPN", "P3", "VPN: a user cannot connect", "Worked", 15),
    (11, 14, 0, "VPN", "P2", "VPN concentrator down", "Worked", 34), (27, 9, 0, "Laptops", "P3", "Laptop asks for the recovery key", "Worked", 12),
    (63, 10, 30, "Meeting rooms", "P3", "Restart a meeting room", "Worked", 11), (35, 8, 20, "Time clocks", "P3", "", "", 41),
    (77, 9, 40, "Stock counting app", "P3", "Stock count does not upload", "Worked", 19), (120, 9, 0, "Expense tool", "P3", "", "", 35),
]
SETTINGS = {"organisation": "Fourth Coffee", "review": "2026-12-24 09:00", "review_days": {"1": 180, "2": 365, "3": 545}, "test_days": 365,
            "draft_days": 60, "incident_days": 90, "incident_min": 3, "reviews_per_week": 2, "needed_sections": ["steps", "verify", "rollback", "escalation"],
            "section_types": ["recovery", "incident", "maintenance"], "holidays": ["2026-12-25", "2027-01-01", "2027-01-06"], "score_amber": 90.0,
            "score_red": 70.0, "previous_score": 58.9,
            "owners": {"service": "Service owners", "knowledge": "Knowledge manager", "ops": "IT operations", "security": "Security team"}}
OLD_WIKI = "http://wiki-old.fourth-coffee.example/"


def build():
    books, links, ids = [], [], {}
    for n, (title, svc, typ, owner, upd, rev, x) in enumerate(RUNBOOKS, 1):
        rid = f"RB-{n:03d}"
        ids.setdefault(title, rid)
        books.append([rid, title, svc, typ, owner, "Left" if x.get("left") else "Active" if owner else "", "Current", upd, rev, x.get("tested", ""),
                      x.get("sections", ALL), x.get("systems", ""), "Yes" if x.get("secret") else "No", f"{WIKI}{41000 + n * 7}"])
        links += [[rid, f"{OLD_WIKI}{svc.lower().replace(' ', '-').replace('é', 'e')}/{k + 1}", "404"] for k in range(x.get("links", 0))]
        links += [[rid, f"{WIKI}{41000 + (n % len(RUNBOOKS) + 1) * 7}", "200"]]
    for n, (title, svc, typ, owner, upd, st) in enumerate(OTHERS, len(RUNBOOKS) + 1):
        books.append([f"RB-{n:03d}", title, svc, typ, owner, "Left" if owner in ("R. Salcedo", "T. Carmona") else "Active", st, upd, "", "", "Steps", "", "No",
                      f"{WIKI}{41000 + n * 7}"])
    inc = []
    for n, (ago, h, m, svc, prio, title, res, mins) in enumerate(sorted(INCIDENTS, key=lambda i: (-i[0], i[1])), 4101):
        t = datetime.combine(REVIEW.date() - timedelta(days=ago), datetime.min.time()) + timedelta(hours=h, minutes=m)
        inc.append([f"{t:%Y-%m-%d %H:%M}", f"INC-{n}", svc, prio, ids.get(title, ""), res, mins])
    return books, links, inc


def _csv(path: Path, head: list[str], rows: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def write(folder: Path) -> None:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    books, links, inc = build()
    _csv(folder / "runbooks.csv", ["ID", "Title", "Service", "Type", "Owner", "OwnerStatus", "Status", "LastUpdated", "LastReviewed", "LastTested", "Sections",
                                   "Systems", "HasSecret", "URL"], books)
    _csv(folder / "services.csv", ["Service", "Tier", "Owner", "NeedsRecovery"], SERVICES)
    _csv(folder / "incidents.csv", ["Opened", "Incident", "Service", "Priority", "Runbook", "Result", "Minutes"], inc)
    _csv(folder / "changes.csv", ["Date", "Change", "Service", "Title", "AffectsRunbooks"],
         [list(c) + ["Yes"] * (5 - len(c)) for c in sorted(CHANGES)])
    _csv(folder / "links.csv", ["Runbook", "Target", "Status"], links)
    _csv(folder / "retired.csv", ["System", "Retired"], RETIRED)
    (folder / "settings.json").write_text(json.dumps(SETTINGS, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
