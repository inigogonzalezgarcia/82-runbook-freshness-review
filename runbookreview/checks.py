"""The review. First the coverage: critical services with no runbook, services that keep failing with none, and services
in the recovery plan with no recovery runbook. Then whether each runbook is still true: it did not work in the last
incident, it names a system that no longer exists, the service has changed since, nobody has reviewed it, nobody has
rehearsed it. Then who answers for it. Then what is on the page: passwords, broken links, missing sections, duplicates,
old drafts. Each finding has a severity, an owner and a due date; a score; decisions; and the list of what to write."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from .model import SECTIONS, Data, Runbook, _norm, parse_d

AREAS = {"coverage": "Services with no runbook", "truth": "Is it still true?", "owner": "Who answers for it", "page": "What is on the page"}
SEV = {"RED": 0, "AMBER": 1}


@dataclass
class Finding:
    code: str
    severity: str
    area: str
    subject: str
    text: str
    owner: str = ""
    due: datetime | None = None
    action: str = ""
    brief: str = ""


@dataclass
class Review:
    findings: list[Finding] = field(default_factory=list)
    runbooks: list[dict] = field(default_factory=list)
    services: list[dict] = field(default_factory=list)
    to_write: list[dict] = field(default_factory=list)
    calendar: list[dict] = field(default_factory=list)
    links: list[dict] = field(default_factory=list)
    decisions: list[dict] = field(default_factory=list)
    score: float = 0.0
    status: str = "GREEN"
    clean: int = 0
    total: int = 0


def pl(n: float, word: str, plural: str | None = None) -> str:
    return f"{n:g} {word if n == 1 else plural or word + 's'}"


def _list(xs, n: int = 6) -> str:
    xs = list(xs)
    return ", ".join(xs[:n]) + (f" and {len(xs) - n} more" if len(xs) > n else "")


def pct(a: float, b: float) -> float:
    return round(100 * a / b, 1) if b else 0.0


def review(d: Data) -> Review:
    s, own = d.settings, d.settings.owners
    rv = Review()
    now, today = s.review, s.review.date()
    off = {parse_d(x) for x in s.holidays}
    bad = defaultdict(set)
    tier = {_norm(x.name): x.tier for x in d.services}
    answer = {_norm(x.name): x.owner or own["service"] for x in d.services}
    live = [r for r in d.runbooks if r.status == "current"]
    drafts = [r for r in d.runbooks if r.status == "draft"]
    by_id = {}
    for r in d.runbooks:
        by_id.setdefault(_norm(r.title), r)
    for r in d.runbooks:
        by_id[_norm(r.id)] = r
    since = now - timedelta(days=s.incident_days)
    recent = [i for i in d.incidents if i.time and since <= i.time <= now]

    def tof(r: Runbook) -> int:
        return tier.get(_norm(r.service), 3)

    def due(days: int) -> datetime:
        x: date = today + timedelta(days=days)
        while x.weekday() >= 5 or x in off:
            x += timedelta(days=1)
        return datetime.combine(x, time(17, 0))

    def add(code, sev, area, subject, text, owner, action, brief, runbooks=(), days=None):
        rv.findings.append(Finding(code, sev, area, subject, text, owner, due(days if days is not None else 5 if sev == "RED" else 20), action, brief))
        for r in runbooks:
            bad[r.id].add(code)

    def of(r: Runbook) -> str:
        return answer.get(_norm(r.service), own["service"])

    # --- services with no runbook
    has = defaultdict(list)
    for r in live:
        has[_norm(r.service)].append(r)
    inc = defaultdict(list)
    for i in recent:
        inc[_norm(i.service)].append(i)
    for x in sorted(d.services, key=lambda x: (x.tier, -len(inc[_norm(x.name)]), x.name)):
        k, n = _norm(x.name), len(inc[_norm(x.name)])
        mins = sum(i.minutes or 0 for i in inc[k])
        spent = f", {pl(n, 'incident')} in {s.incident_days} days ({mins:g} minutes to restore)" if n else ""
        if not has[k] and (x.tier == 1 or n >= s.incident_min):
            add("NO-RUNBOOK", "RED" if x.tier == 1 else "AMBER", "coverage", x.name, f"{x.name} (tier {x.tier}): no current runbook{spent}",
                x.owner or own["service"], "Write it with whoever solved the last incident, while they remember it (docs/runbook-template.md)",
                f"{x.name}: no runbook", days=10 if x.tier == 1 else 20)
            rv.to_write.append({"service": x.name, "tier": x.tier, "write": "incident runbook", "why": f"none{spent}", "owner": x.owner,
                                "incidents": n, "minutes": f"{mins:g}", "last_incident": max((i.id for i in inc[k] if i.time), default="")})
        elif x.recovery and not any(r.type == "recovery" for r in has[k]):
            add("NO-RECOVERY", "RED" if x.tier == 1 else "AMBER", "coverage", x.name, f"{x.name} (tier {x.tier}): in the recovery plan with no recovery "
                "runbook", x.owner or own["service"], "Write the recovery runbook and rehearse it in the next DR test", f"{x.name}: no recovery runbook",
                days=15 if x.tier == 1 else 30)
            rv.to_write.append({"service": x.name, "tier": x.tier, "write": "recovery runbook", "why": "in the recovery plan", "owner": x.owner,
                                "incidents": n, "minutes": f"{mins:g}", "last_incident": ""})
    rv.to_write.sort(key=lambda r: (r["tier"], -r["incidents"], r["service"]))

    # --- is it still true?
    used = defaultdict(list)
    for i in recent:
        r = by_id.get(_norm(i.runbook)) if i.runbook else None
        if r:
            used[r.id].append(i)
    for r in live:
        # what went wrong and has not been corrected since
        wrong = [i for i in used[r.id] if i.result in ("failed", "partly") and not (r.updated and r.updated > i.time.date())]
        if wrong:
            last = max(wrong, key=lambda i: i.time)
            red = last.result == "failed"
            add("DID-NOT-WORK", "RED" if red else "AMBER", "truth", r.id, f"{r.title}: {'did not work' if last.result == 'failed' else 'worked only in part'}"
                f" in {last.id} on {last.time:%a %d %b}" + (f", {last.minutes:g} minutes to restore" if last.minutes else "")
                + (f" ({pl(len(wrong), 'time')} in {s.incident_days} days)" if len(wrong) > 1 else "") + ", and has not been corrected since", of(r),
                "Correct it with the engineer who was on call, and close the incident's follow-up only when it is done", f"{r.title}: {'did not work' if last.result == 'failed' else 'worked only in part'}", [r],
                3 if red else 10)
    gone = [(r, [d.retired[_norm(x)] for x in r.systems if _norm(x) in d.retired]) for r in live]
    for r, xs in [(r, xs) for r, xs in gone if xs]:
        red = tof(r) == 1
        add("RETIRED-SYSTEM", "RED" if red else "AMBER", "truth", r.id, f"{r.title}: names {_list(n + (f' (retired {w:%b %Y})' if w else '') for n, w in xs)}",
            of(r), "Replace it with the system in use today, or delete the step", f"{r.title}: names a retired system", [r], 5 if red else 20)
    changed = []
    for r in live:
        cs = [c for c in d.changes if _norm(c.service) == _norm(r.service) and c.impact and c.time and r.seen and r.seen < c.time <= today]
        if cs:
            changed.append((r, max(cs, key=lambda c: c.time), len(cs)))
    for r, c, n in [x for x in changed if tof(x[0]) == 1]:
        add("CHANGED-SINCE", "AMBER", "truth", r.id, f"{r.title}: last reviewed on {r.seen:%d %b %Y}, and {r.service} has changed "
            + (f"since ({c.id}" if n == 1 else f"{n} times since (the last one, {c.id}") + f" on {c.time:%d %b %Y}: {c.title})", of(r), "Read it against the change and confirm or correct each step",
            f"{r.title}: behind {c.id}", [r], 10)
    rest = [x for x in changed if tof(x[0]) != 1]
    if rest:
        add("CHANGED-SINCE", "AMBER", "truth", "Tiers 2 and 3", f"{pl(len(rest), 'runbook')} not reviewed since the service changed: "
            + _list(f"{r.id} {r.title} ({c.id})" for r, c, _ in rest), own["knowledge"], "Send each one to its owner with the change next to it",
            f"{pl(len(rest), 'runbook')} behind a change", [r for r, _, _ in rest], 20)

    def limit(r: Runbook) -> int:
        return int(s.review_days.get(str(tof(r)), 365))
    stale = [r for r in live if not r.seen or (today - r.seen).days > limit(r)]
    for t in sorted({tof(r) for r in stale}):
        xs = sorted([r for r in stale if tof(r) == t], key=lambda r: r.seen or date.min)
        add("NOT-REVIEWED", "AMBER", "truth", f"Tier {t}", f"{pl(len(xs), 'runbook')} of tier {t} services not reviewed in {s.review_days.get(str(t), 365)} days: "
            + _list(f"{r.id} {r.title} ({f'{r.seen:%b %Y}' if r.seen else 'never'})" for r in xs), own["knowledge"],
            "One read by the owner: confirm the date, correct it or archive it (review-calendar.csv spreads them over the weeks)",
            f"tier {t}: {pl(len(xs), 'runbook')} not reviewed", xs, 15 if t == 1 else 30)
    rehearse = [r for r in live if r.type == "recovery" and tof(r) == 1 and (not r.tested or (today - r.tested).days > s.test_days)]
    if rehearse:
        add("NOT-REHEARSED", "AMBER", "truth", "Recovery", f"{pl(len(rehearse), 'recovery runbook')} of tier 1 services not rehearsed in {s.test_days} days: "
            + _list(f"{r.id} {r.title} ({f'last {r.tested:%b %Y}' if r.tested else 'never'})" for r in rehearse), own["ops"],
            "Put them in the next DR test, followed by somebody who did not write them", f"{pl(len(rehearse), 'recovery runbook')} not rehearsed", rehearse, 30)

    # --- who answers for it
    left = [r for r in live if r.owner and r.owner_status == "left"]
    for p in sorted({r.owner for r in left}):
        xs = [r for r in left if r.owner == p]
        t1 = [r for r in xs if tof(r) == 1]
        add("OWNER-LEFT", "RED" if t1 else "AMBER", "owner", p, f"{p} has left and still owns {pl(len(xs), 'runbook')}"
            + (f", {len(t1)} of tier 1 services" if t1 else "") + ": " + _list(f"{r.id} {r.title}" for r in xs), own["knowledge"],
            "Give each one to the team of its service, and add runbooks to the leaver checklist", f"{p}: {pl(len(xs), 'runbook')}", xs, 5 if t1 else 15)
    nobody = [r for r in live if not r.owner]
    if nobody:
        add("NO-OWNER", "AMBER", "owner", "Runbooks", f"{pl(len(nobody), 'runbook')} with no owner: " + _list(f"{r.id} {r.title}" for r in nobody),
            own["knowledge"], "Name the owner from the service; what nobody claims is archived", f"{pl(len(nobody), 'runbook')} with no owner", nobody, 15)

    # --- what is on the page
    for r in [r for r in d.runbooks if r.secret and r.status != "archived"]:
        add("SECRET-IN-PAGE", "RED", "page", r.id, f"{r.title}: a password is written on the page", own["security"],
            "Change the password today, move it to the vault and remove it from the page and its history", f"{r.title}: password on the page", [r], 0)
    dead = defaultdict(list)
    for x in d.links:
        r = by_id.get(_norm(x.runbook))
        if x.broken and r and r.status == "current":
            dead[r.id].append(x.target)
            rv.links.append({"runbook": r.id, "title": r.title, "tier": tof(r), "owner": r.owner, "target": x.target})
    if dead:
        add("BROKEN-LINK", "AMBER", "page", "Runbooks", f"{pl(sum(len(v) for v in dead.values()), 'broken link')} in {pl(len(dead), 'runbook')}: "
            + _list(f"{k} ({len(v)})" for k, v in sorted(dead.items(), key=lambda kv: -len(kv[1]))), own["knowledge"],
            "Fix them from links.csv; if most point to the same old place, one search and replace solves it",
            f"{pl(len(dead), 'runbook')} with broken links", [by_id[_norm(k)] for k in dead], 15)
    need = [x for x in s.needed_sections]
    miss = [(r, [x for x in need if x not in r.sections]) for r in live if r.sections is not None and r.type in s.section_types]
    miss = [(r, m) for r, m in miss if m]
    if miss:
        count = {k: sum(1 for _, m in miss if k in m) for k in need}
        add("MISSING-SECTION", "AMBER", "page", "Runbooks", f"{pl(len(miss), 'runbook')} with a part missing ("
            + ", ".join(f"{SECTIONS.get(k, k)}: {n}" for k, n in count.items() if n) + "): " + _list(f"{r.id} {r.title}" for r, _ in miss), own["service"],
            "Add how to check that it worked and how to go back before anything else", f"{pl(len(miss), 'runbook')} with a part missing", [r for r, _ in miss], 20)
    same = defaultdict(list)
    for r in live:
        same[(_norm(r.service), _norm(r.title))].append(r)
    for xs in [v for v in same.values() if len(v) > 1]:
        add("DUPLICATE", "AMBER", "page", xs[0].title, f"{xs[0].title}: {pl(len(xs), 'current copy', 'current copies')} ({', '.join(r.id for r in xs)}), and "
            "nobody knows which one is right", of(xs[0]), "Keep one, move what is missing into it and archive the rest", f"{xs[0].title}: {len(xs)} copies", xs, 10)
    old = [r for r in drafts if r.seen and (today - r.seen).days > s.draft_days]
    if old:
        add("OLD-DRAFT", "AMBER", "page", "Drafts", f"{pl(len(old), 'draft')} untouched for more than {s.draft_days} days: "
            + _list(f"{r.id} {r.title} ({r.seen:%b %Y})" for r in old), own["knowledge"], "Publish it or delete it", f"{pl(len(old), 'old draft')}", (), 20)

    # --- tables
    for r in sorted(d.runbooks, key=lambda r: (tof(r), r.id)):
        if r.status == "archived":
            continue
        rv.runbooks.append({"id": r.id, "title": r.title, "service": r.service, "tier": tof(r), "type": r.type, "status": r.status, "owner": r.owner,
                            "owner_status": r.owner_status if r.owner else "", "last_updated": f"{r.updated:%Y-%m-%d}" if r.updated else "",
                            "last_reviewed": f"{r.reviewed:%Y-%m-%d}" if r.reviewed else "", "last_tested": f"{r.tested:%Y-%m-%d}" if r.tested else "",
                            "used": len(used[r.id]), "broken_links": len(dead.get(r.id, ())), "url": r.url, "findings": " ".join(sorted(bad[r.id]))})
    for x in sorted(d.services, key=lambda x: (x.tier, x.name)):
        k = _norm(x.name)
        xs = inc[k]
        rv.services.append({"service": x.name, "tier": x.tier, "owner": x.owner, "runbooks": len(has[k]),
                            "recovery": "" if not x.recovery else "yes" if any(r.type == "recovery" for r in has[k]) else "no",
                            "incidents": len(xs), "with_runbook": sum(1 for i in xs if by_id.get(_norm(i.runbook)) and i.runbook),
                            "minutes": f"{sum(i.minutes or 0 for i in xs):g}", "to_fix": sum(1 for r in has[k] if bad[r.id])})
    # the review calendar: the overdue ones first by tier, a few a week for each reviewer
    order = sorted([r for r in live if r in stale or "CHANGED-SINCE" in bad[r.id]], key=lambda r: (tof(r), r.seen or date.min, r.id))
    load_ = defaultdict(int)
    for r in order:
        who = r.owner if r.owner and r.owner_status == "active" else of(r)
        week = load_[who] // max(1, int(s.reviews_per_week))
        load_[who] += 1
        rv.calendar.append({"due": f"{due(7 * (week + 1)):%Y-%m-%d}", "id": r.id, "title": r.title, "service": r.service, "tier": tof(r), "reviewer": who,
                            "last_seen": f"{r.seen:%Y-%m-%d}" if r.seen else "", "why": " ".join(sorted(bad[r.id] & {"NOT-REVIEWED", "CHANGED-SINCE"}))})
    rv.calendar.sort(key=lambda r: (r["due"], r["tier"], r["id"]))

    rv.total = len(live)
    rv.clean = sum(1 for r in live if not bad[r.id])
    rv.score = pct(rv.clean, rv.total) if rv.total else 100.0

    def fs(*codes, sev=None):
        return [f for f in rv.findings if f.code in codes and (sev is None or f.severity == sev)]

    def dec(t, found, owner_, days_):
        if found:
            rv.decisions.append({"decision": t, "detail": "; ".join(dict.fromkeys(f.brief for f in found)), "owner": owner_, "due": due(days_)})
    dec("Take the passwords off the pages, today", fs("SECRET-IN-PAGE"), own["security"], 0)
    dec("Correct the runbooks that would make an incident worse", fs("DID-NOT-WORK") + fs("RETIRED-SYSTEM", sev="RED"), own["ops"], 5)
    dec("Write the ones that are missing, in this order", fs("NO-RUNBOOK", "NO-RECOVERY"), own["service"], 20)
    dec("Give every runbook an owner who works here", fs("OWNER-LEFT", "NO-OWNER"), own["knowledge"], 10)
    dec("Review what the changes left behind, a few each week", fs("CHANGED-SINCE", "NOT-REVIEWED", "NOT-REHEARSED") + fs("RETIRED-SYSTEM", sev="AMBER"),
        own["knowledge"], 30)
    dec("Tidy the pages", fs("BROKEN-LINK", "MISSING-SECTION", "DUPLICATE", "OLD-DRAFT"), own["knowledge"], 30)

    red = any(f.severity == "RED" for f in rv.findings)
    amber = any(f.severity == "AMBER" for f in rv.findings)
    rv.status = "RED" if red or rv.score < s.score_red else "AMBER" if amber or rv.score < s.score_amber else "GREEN"
    rv.findings.sort(key=lambda f: (SEV[f.severity], list(AREAS).index(f.area)))
    return rv


def summary(d: Data, rv: Review) -> dict:
    s = d.settings
    since = s.review - timedelta(days=s.incident_days)
    recent = [i for i in d.incidents if i.time and since <= i.time <= s.review]
    codes = [set(r["findings"].split()) for r in rv.runbooks if r["status"] == "current"]
    ran = [i for i in recent if i.runbook]

    def avg(xs):
        xs = [i.minutes for i in xs if i.minutes]
        return round(sum(xs) / len(xs)) if xs else 0
    return {"status": rv.status, "score": rv.score, "previous": s.previous_score, "items": rv.total, "clean": rv.clean, "services": len(d.services),
            "tier1": sum(1 for x in d.services if x.tier == 1), "covered": sum(1 for x in rv.services if x["runbooks"]),
            "missing": len(rv.to_write), "failed": sum(1 for c in codes if "DID-NOT-WORK" in c),
            "changed": sum(1 for c in codes if "CHANGED-SINCE" in c), "stale": sum(1 for c in codes if "NOT-REVIEWED" in c),
            "orphans": sum(1 for c in codes if c & {"OWNER-LEFT", "NO-OWNER"}), "retired": sum(1 for c in codes if "RETIRED-SYSTEM" in c),
            "broken": len(rv.links), "incidents": len(recent), "with_runbook": len(ran), "mins_worked": avg([i for i in ran if i.result == "worked"]),
            "mins_none": avg([i for i in recent if not i.runbook]),
            "red": sum(1 for f in rv.findings if f.severity == "RED"), "amber": sum(1 for f in rv.findings if f.severity == "AMBER"),
            "decisions": len(rv.decisions)}
