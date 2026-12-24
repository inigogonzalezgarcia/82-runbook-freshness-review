"""Read-only export of the runbooks in Confluence Cloud to runbooks.csv and links.csv.

Reads the current pages of one or more spaces (optionally only those with a label), with their owner and
whether that account is still active, the date of the last version, the headings, the links, the retired systems they
name, and whether a password seems to be written on the page. The password itself is never printed or saved: only Yes.

    export CONFLUENCE_URL=https://your-site.atlassian.net
    export CONFLUENCE_USER=you@example.com CONFLUENCE_TOKEN=...      # an API token of a user who can only read
    python scripts/export_confluence.py --space OPS --label runbook --retired data/retired.csv --check-links --out data/

It changes nothing: every request is a GET, except the user lookup, which the API only offers as a POST. Fill in Service
and Type (or take them from your own labels), the review and test dates, and check HasSecret by hand. Standard library
only. docs/confluence-export.md explains each column.
"""
from __future__ import annotations

import argparse
import base64
import csv
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

SECRET = re.compile(r"(?:password|passwd|pwd|contrase(?:n|ñ)a|clave)\s*(?:is|es)?\s*[:=]\s*(?!\s|\*{3}|<|see\b|in the\b|ver\b)\S{6,}", re.I)


class Site:
    def __init__(self, base: str, user: str, token: str):
        self.base = base.rstrip("/")
        self.head = {"Authorization": "Basic " + base64.b64encode(f"{user}:{token}".encode()).decode(), "Accept": "application/json"}

    def call(self, path: str, body: dict | None = None) -> dict:
        data = json.dumps(body).encode() if body is not None else None
        head = dict(self.head, **({"Content-Type": "application/json"} if data else {}))
        with urllib.request.urlopen(urllib.request.Request(self.base + path, data=data, headers=head), timeout=60) as r:
            return json.load(r)

    def pages(self, path: str) -> list[dict]:
        """Every page of a v2 collection: the next one comes in _links.next."""
        out = []
        while path:
            body = self.call(path)
            out += body.get("results", [])
            path = (body.get("_links") or {}).get("next")
        return out


def text(storage: str) -> str:
    """The page as plain text, with line breaks where the blocks end."""
    s = re.sub(r"<!\[CDATA\[(.*?)\]\]>", lambda m: "\n" + html.escape(m.group(1)) + "\n", storage, flags=re.S)      # code blocks
    s = re.sub(r"</(p|h[1-6]|li|tr|td|th|div)>|<br\s*/?>", "\n", s)
    return html.unescape(re.sub(r"<[^>]+>", "", s))


def headings(storage: str) -> list[str]:
    return [t for t in (re.sub(r"\s+", " ", text(h)).strip().replace(";", ",") for h in re.findall(r"<h[1-6][^>]*>(.*?)</h[1-6]>", storage, re.S)) if t]


def web_links(storage: str) -> list[str]:
    return list(dict.fromkeys(html.unescape(x) for x in re.findall(r'<a[^>]+href="(https?://[^"]+)"', storage)))


def page_links(storage: str) -> list[str]:
    return list(dict.fromkeys(html.unescape(x) for x in re.findall(r'<ri:page[^>]*ri:content-title="([^"]+)"', storage)))


def check(url: str) -> str:
    """The status of a link, without the Confluence credentials."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "runbook-review"}), timeout=15) as r:
            return str(r.status)
    except urllib.error.HTTPError as exc:
        return str(exc.code)
    except (urllib.error.URLError, TimeoutError, ValueError, OSError):
        return "unreachable"


def write(path: Path, head: list[str], rows: list[list]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--space", action="append", required=True, help="space key; repeat it for more than one")
    p.add_argument("--label", help="only the pages with this label")
    p.add_argument("--retired", type=Path, help="retired.csv, to look for those names in the pages")
    p.add_argument("--check-links", action="store_true", help="ask for every web link (HEAD); without it their status stays empty")
    p.add_argument("--out", type=Path, default=Path("data"))
    a = p.parse_args(argv)
    env = [os.environ.get(k, "") for k in ("CONFLUENCE_URL", "CONFLUENCE_USER", "CONFLUENCE_TOKEN")]
    if not all(env):
        print("error: set CONFLUENCE_URL, CONFLUENCE_USER and CONFLUENCE_TOKEN", file=sys.stderr)
        return 2
    site = Site(*env)
    gone = []
    if a.retired:
        with open(a.retired, newline="", encoding="utf-8-sig") as fh:
            gone = [r["System"].strip() for r in csv.DictReader(fh) if r.get("System", "").strip()]

    pages = []
    for sp in site.pages("/wiki/api/v2/spaces?limit=250&keys=" + ",".join(urllib.parse.quote(k) for k in a.space)):
        pages += site.pages(f"/wiki/api/v2/spaces/{sp['id']}/pages?status=current&body-format=storage&limit=100")
    titles = {x["title"] for x in pages}                   # before the label filter: a link may go to any page of these spaces
    if a.label:
        keep = {x["id"] for lb in site.pages("/wiki/api/v2/labels?limit=250") if lb.get("name") == a.label
                for x in site.pages(f"/wiki/api/v2/labels/{lb['id']}/pages?limit=100")}
        pages = [x for x in pages if x["id"] in keep]
    ids = sorted({x["ownerId"] for x in pages if x.get("ownerId")})
    people = {}
    for i in range(0, len(ids), 100):
        for u in site.call("/wiki/api/v2/users-bulk", {"accountIds": ids[i:i + 100]}).get("results", []):
            people[u["accountId"]] = (u.get("displayName", ""), "Active" if u.get("accountStatus") == "active" else "Left")

    books, links = [], []
    for x in pages:
        body = ((x.get("body") or {}).get("storage") or {}).get("value", "")
        plain = text(body)
        name, status = people.get(x.get("ownerId"), ("", ""))
        named = [n for n in gone if re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", plain, re.I)]
        books.append([x["id"], x["title"], "", "", name, status, "Current", ((x.get("version") or {}).get("createdAt") or "")[:10], "", "",
                      ";".join(headings(body)), ";".join(named), "Yes" if SECRET.search(plain) else "No",
                      site.base + "/wiki" + (x.get("_links") or {}).get("webui", "")])
        links += [[x["id"], u, check(u) if a.check_links else ""] for u in web_links(body)]
        links += [[x["id"], t, "not in these spaces"] for t in page_links(body) if t not in titles]
    a.out.mkdir(parents=True, exist_ok=True)
    write(a.out / "runbooks.csv", ["ID", "Title", "Service", "Type", "Owner", "OwnerStatus", "Status", "LastUpdated", "LastReviewed", "LastTested", "Sections",
                                   "Systems", "HasSecret", "URL"], books)
    write(a.out / "links.csv", ["Runbook", "Target", "Status"], links)
    print(f"{len(books)} runbooks and {len(links)} links to {a.out}/")
    print("Fill in Service and Type, and the review and test dates; open every page with HasSecret = Yes and check it (docs/confluence-export.md).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
