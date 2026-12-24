"""Loading: every runbook with its service, type, owner, dates, sections and the systems it names (runbooks.csv); the
services with their criticality and recovery needs (services.csv); the incidents with the runbook used and whether it
worked (incidents.csv); the changes on each service (changes.csv); the links in the runbooks (links.csv); and the systems
that no longer exist (retired.csv). Forgiving column names. runbooks.csv is required."""
from __future__ import annotations

import csv
import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

RUNBOOK_ALIASES = {"id": ["ID", "Runbook", "PageID", "Page ID", "Key", "Number"], "title": ["Title", "Name", "Page"],
                   "service": ["Service", "Application", "Business service", "CI"], "type": ["Type", "Category", "Kind"],
                   "owner": ["Owner", "PageOwner", "Author", "Responsible"], "owner_status": ["OwnerStatus", "Owner status", "AccountStatus"],
                   "status": ["Status", "State"], "updated": ["LastUpdated", "Last updated", "Updated", "Modified", "LastModified"],
                   "reviewed": ["LastReviewed", "Last reviewed", "LastReview", "Reviewed"], "tested": ["LastTested", "Last tested", "LastRehearsed"],
                   "sections": ["Sections", "Headings", "Contents"], "systems": ["Systems", "Mentions", "Hosts", "References"],
                   "secret": ["HasSecret", "Secret", "Password in page"], "url": ["URL", "Link", "Web"]}
SERVICE_ALIASES = {"name": ["Service", "Name", "Application", "Business service"], "tier": ["Tier", "Criticality", "Level", "Priority"],
                   "owner": ["Owner", "ServiceOwner", "Service owner", "Team"], "recovery": ["NeedsRecovery", "Needs recovery", "InDRPlan", "DR"]}
INCIDENT_ALIASES = {"time": ["Opened", "Time", "Date", "Created", "OpenedAt"], "id": ["ID", "Incident", "Number", "Key"],
                    "service": ["Service", "Application", "Business service", "CI"], "priority": ["Priority", "Severity"],
                    "runbook": ["Runbook", "RunbookUsed", "Runbook used", "KB", "Knowledge article"],
                    "result": ["Result", "RunbookResult", "Runbook result", "Did it work"], "minutes": ["Minutes", "Duration", "MinutesToRestore", "MTTR"]}
CHANGE_ALIASES = {"time": ["Date", "Time", "Implemented", "Closed"], "id": ["ID", "Change", "Number", "Key"],
                  "service": ["Service", "Application", "Business service", "CI"], "title": ["Title", "Summary", "Short description"],
                  "impact": ["AffectsRunbooks", "Affects runbooks", "Runbook impact", "ProcedureImpact"]}
LINK_ALIASES = {"runbook": ["Runbook", "ID", "PageID", "Page"], "target": ["Target", "URL", "Link"], "status": ["Status", "Result", "Code"]}
RETIRED_ALIASES = {"name": ["System", "Name", "Host", "CI"], "date": ["Retired", "RetiredOn", "Retired on", "Date"]}
FILES = {"runbooks.csv": "Runbooks", "services.csv": "Services", "incidents.csv": "Incidents", "changes.csv": "Changes", "links.csv": "Links",
         "retired.csv": "Retired systems"}
SECTIONS = {"when": "when to use it", "steps": "steps", "verify": "how to check it worked", "rollback": "how to go back", "escalation": "who to call"}


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def yes(v) -> bool:
    return _norm(v) in {"yes", "y", "true", "1", "x", "si"}


def parse_dt(v) -> datetime | None:
    s = str(v or "").strip().replace("Z", "")
    if "." in s and ":" in s:
        s = s.split(".")[0]
    s = re.sub(r"[+-]\d\d:?\d\d$", "", s) if "T" in s else s
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d",
                "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def parse_d(v) -> date | None:
    x = parse_dt(v)
    return x.date() if x else None


def num(v) -> float | None:
    s = str(v or "").strip()
    try:
        return float(s.replace(",", ".")) if s else None
    except ValueError:
        return None


def items(v) -> list[str]:
    return [x.strip() for x in re.split(r"[;|\n]", str(v or "")) if x.strip()]


def kind(v) -> str:
    """The type of runbook, normalised: recovery, incident, maintenance, access or procedure."""
    n = _norm(v)
    for k, words in (("recovery", ("recover", "restore", "failover", "dr")), ("incident", ("incident", "troubleshoot", "restart", "outage")),
                     ("maintenance", ("maint", "patch", "deploy", "release")), ("access", ("access", "account", "onboard", "joiner"))):
        if any(w in n for w in words):
            return k
    return "procedure"


def state(v) -> str:
    n = _norm(v)
    return "draft" if "draft" in n else "archived" if any(w in n for w in ("archiv", "retired", "obsolete", "trash")) else "current"


def person(v) -> str:
    n = _norm(v)
    return "left" if any(w in n for w in ("left", "leaver", "inactive", "closed", "deactiv", "disabled", "unlicensed")) else "active"


def section(v) -> str:
    """Maps a heading of the page to one of the sections a runbook needs."""
    n = _norm(v)
    for k, words in (("rollback", ("rollback", "roll back", "go back", "undo", "vuelta atras")),
                     ("verify", ("verif", "check it", "validat", "confirm", "comprob")),
                     ("escalation", ("escalat", "who to call", "contact", "escalado")),
                     ("when", ("when to", "symptom", "trigger", "scope", "purpose", "cuando", "sintoma")),
                     ("steps", ("step", "procedure", "how to", "paso"))):
        if n == k or any(w in n for w in words):
            return k
    return n


def outcome(v) -> str:
    n = _norm(v)
    if any(w in n for w in ("partly", "partial", "in part", "some steps", "en parte")):
        return "partly"
    if n in {"no", "failed", "wrong"} or any(w in n for w in ("did not", "didn't", "not work", "fail", "wrong", "outdated")):
        return "failed"
    if n in {"yes", "ok", "worked", "si"} or "work" in n:
        return "worked"
    return ""


def broken(v) -> bool:
    n = _norm(v)
    m = re.search(r"\b([1-5]\d\d)\b", n)
    if m:
        return int(m.group(1)) in (404, 410) or int(m.group(1)) >= 500
    return any(w in n for w in ("broken", "not found", "missing", "dead", "unreachable"))


@dataclass
class Runbook:
    id: str
    title: str = ""
    service: str = ""
    type: str = "procedure"
    owner: str = ""
    owner_status: str = "active"
    status: str = "current"
    updated: date | None = None
    reviewed: date | None = None
    tested: date | None = None
    sections: set | None = None               # None: the export does not say
    systems: list[str] = field(default_factory=list)
    secret: bool = False
    url: str = ""

    @property
    def seen(self) -> date | None:
        """The last day somebody read it critically: a review, or an update."""
        return max((x for x in (self.updated, self.reviewed) if x), default=None)


@dataclass
class Service:
    name: str
    tier: int = 3
    owner: str = ""
    recovery: bool = False


@dataclass
class Incident:
    time: datetime | None
    id: str
    service: str = ""
    priority: str = ""
    runbook: str = ""
    result: str = ""
    minutes: float | None = None


@dataclass
class Change:
    time: date | None
    id: str
    service: str = ""
    title: str = ""
    impact: bool = True                       # False: a change that leaves the procedures as they are


@dataclass
class Link:
    runbook: str
    target: str = ""
    broken: bool = False


@dataclass
class Settings:
    organisation: str = "Your organisation"
    review: datetime = field(default_factory=datetime.now)
    review_days: dict = field(default_factory=lambda: {"1": 180, "2": 365, "3": 545})   # how often a runbook is reviewed, by tier of its service
    test_days: int = 365                      # a recovery runbook of a tier 1 service rehearsed at least once a year
    draft_days: int = 60                      # a draft older than this is finished or deleted
    incident_days: int = 90                   # incidents looked at
    reviews_per_week: int = 2                 # how many the calendar gives each reviewer a week
    incident_min: int = 3                     # a service with this many incidents and no runbook gets one, whatever its tier
    needed_sections: list = field(default_factory=lambda: ["steps", "verify", "rollback", "escalation"])
    section_types: list = field(default_factory=lambda: ["recovery", "incident", "maintenance"])
    holidays: list = field(default_factory=list)
    score_amber: float = 90.0
    score_red: float = 70.0
    previous_score: float | None = None
    owners: dict = field(default_factory=lambda: {"service": "Service owners", "knowledge": "Knowledge manager", "ops": "IT operations",
                                                  "security": "Security team"})


@dataclass
class Data:
    runbooks: list[Runbook]
    services: list[Service] = field(default_factory=list)
    incidents: list[Incident] = field(default_factory=list)
    changes: list[Change] = field(default_factory=list)
    links: list[Link] = field(default_factory=list)
    retired: dict = field(default_factory=dict)
    settings: Settings = field(default_factory=Settings)
    files: dict = field(default_factory=dict)


def _read(path: Path) -> list[dict]:
    raw = path.read_bytes()
    text = raw.decode("utf-16") if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else raw.decode("utf-8-sig")
    lines = [ln for ln in text.splitlines() if not ln.startswith("#TYPE")]
    head = lines[0] if lines else ""
    delim = "," if head.count(",") >= head.count(";") else ";"
    return list(csv.DictReader(lines, delimiter=delim))


def _rows(path: Path, aliases: dict) -> tuple[list[dict], set]:
    """The rows with our own column names, and which of our columns the file has."""
    rows = _read(path)
    fields = list(rows[0].keys()) if rows else []
    lower = {_norm(f): f for f in fields if f}
    pick = {}
    for k, names in aliases.items():
        for n in names:
            if _norm(n) in lower:
                pick[k] = lower[_norm(n)]
                break
    return [{k: str(r.get(col) or "").strip() for k, col in pick.items()} for r in rows], set(pick)


def _settings(path: Path) -> Settings:
    s = Settings()
    if not path.exists():
        return s
    for k, v in json.loads(path.read_text(encoding="utf-8")).items():
        if k == "review":
            s.review = parse_dt(v) or s.review
        elif k in ("owners", "review_days") and isinstance(v, dict):
            getattr(s, k).update({str(a): b for a, b in v.items()})
        elif hasattr(s, k):
            setattr(s, k, v)
    return s


def _tier(v) -> int:
    m = re.search(r"[1-3]", str(v or ""))
    if m:
        return int(m.group())
    n = _norm(v)
    return 1 if "crit" in n else 2 if n in {"high", "important"} else 3


def load(folder: Path) -> Data:
    folder = Path(folder)
    if not (folder / "runbooks.csv").exists():
        raise FileNotFoundError(f"{folder / 'runbooks.csv'} not found: see docs/data-format.md")
    d = Data(runbooks=[], settings=_settings(folder / "settings.json"))
    rows, cols = _rows(folder / "runbooks.csv", RUNBOOK_ALIASES)
    for r in rows:
        if not (r.get("id") or r.get("title")):
            continue
        d.runbooks.append(Runbook(r.get("id") or r["title"], r.get("title") or r["id"], r.get("service", ""), kind(r.get("type")), r.get("owner", ""),
                                  person(r.get("owner_status")), state(r.get("status")), parse_d(r.get("updated")), parse_d(r.get("reviewed")),
                                  parse_d(r.get("tested")), {section(x) for x in items(r.get("sections"))} if "sections" in cols else None,
                                  items(r.get("systems")), yes(r.get("secret")), r.get("url", "")))
    d.files = {"runbooks.csv": len(d.runbooks)}

    def rest(name, aliases, need, make, into):
        if (folder / name).exists():
            for r in _rows(folder / name, aliases)[0]:
                if r.get(need):
                    into.append(make(r))
            d.files[name] = len(into)
    rest("services.csv", SERVICE_ALIASES, "name", lambda r: Service(r["name"], _tier(r.get("tier")), r.get("owner", ""), yes(r.get("recovery"))), d.services)
    rest("incidents.csv", INCIDENT_ALIASES, "service", lambda r: Incident(parse_dt(r.get("time")), r.get("id", ""), r["service"], r.get("priority", ""),
                                                                          r.get("runbook", ""), outcome(r.get("result")), num(r.get("minutes"))), d.incidents)
    rest("changes.csv", CHANGE_ALIASES, "service", lambda r: Change(parse_d(r.get("time")), r.get("id", ""), r["service"], r.get("title", ""),
                                                                   not r.get("impact") or yes(r["impact"])), d.changes)
    rest("links.csv", LINK_ALIASES, "runbook", lambda r: Link(r["runbook"], r.get("target", ""), broken(r.get("status"))), d.links)
    gone: list = []
    rest("retired.csv", RETIRED_ALIASES, "name", lambda r: (r["name"], parse_d(r.get("date"))), gone)
    d.retired = {_norm(n): (n, when) for n, when in gone}
    return d
