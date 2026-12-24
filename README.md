# Runbook Freshness Review

The question for the monthly review of the team's knowledge: if this service fails tonight, is there a runbook, and is
it still true? It reads every runbook with its owner, its dates, its sections and the systems it names, the services
with their criticality, the incidents with the runbook used and whether it worked, the changes since, the links in the
pages and the systems that no longer exist, and puts together:

- **Services with no runbook:** critical services with none, smaller ones that keep failing with none, and services in the recovery plan with no recovery runbook.
- **Is it still true?** Runbooks that did not work in the last incident and nobody has corrected, that name a retired system, that nobody has read since the service changed or in the time its tier allows, and recovery runbooks nobody has rehearsed.
- **Who answers for it:** owners who have left, and runbooks with no owner.
- **What is on the page:** passwords, broken links, missing parts (how to check it worked, how to go back, who to call), duplicates and old drafts.

Every finding has an owner and a due date, the share of runbooks with nothing to fix is the **score**, the choices
(take the passwords off the pages, correct what would make an incident worse, write the missing ones, give every runbook
an owner, review what the changes left behind, tidy the pages) become **decisions**, `to-write.csv` is the list of what
to write in order, `review-calendar.csv` gives each reviewer a few a week, and `runbook-pack.md` is the page for the
review.

Python 3.10+, standard library only. It runs with fictional demo data out of the box. A read-only exporter reads the
pages from Confluence Cloud ([docs/confluence-export.md](docs/confluence-export.md)), and
[docs/runbook-template.md](docs/runbook-template.md) is a runbook template with the parts the review looks for.

It sits next to [30-jira-confluence-admin-kit](https://github.com/inigogonzalezgarcia/30-jira-confluence-admin-kit), for
the licences, spaces and admins of the same Confluence,
[36-major-incident-command-kit](https://github.com/inigogonzalezgarcia/36-major-incident-command-kit), for the hours when
the runbook is needed, and [65-application-operations-review](https://github.com/inigogonzalezgarcia/65-application-operations-review),
for the applications behind the services.

![Report generated from the demo data](docs/report.webp)

## Why

A runbook is right on the day it is written, and nobody is told the day it stops being right. The monthly review usually
finds the same things:

- the runbook for the most important service names a server that was retired in the spring;
- it failed in the last big incident, everyone said it had to be corrected, and it has not been;
- its owner left in the summer, so the reminders go to a closed account;
- the service with the most incidents has no runbook at all, because the same person always fixes it;
- there is a password on a page that the whole company can read.

The review reads all of it together, and turns it into a short list of decisions. The limits are in `settings.json`; the
rules are in `runbookreview/checks.py`.

## What it checks

| Area | Code | Finding | Severity |
|---|---|---|---|
| Services with no runbook | NO-RUNBOOK | A tier 1 service with none, or any service with 3 incidents in 90 days and none | RED for tier 1 |
| Services with no runbook | NO-RECOVERY | In the recovery plan, with no recovery runbook | RED for tier 1 |
| Is it still true? | DID-NOT-WORK | It failed, in whole or in part, in an incident and has not been corrected since | RED if it failed |
| Is it still true? | RETIRED-SYSTEM | It names a system that no longer exists | RED for tier 1 |
| Is it still true? | CHANGED-SINCE | Nobody has read it since the service changed | AMBER |
| Is it still true? | NOT-REVIEWED | Not read in 180 days (tier 1), 365 (tier 2) or 545 (tier 3) | AMBER |
| Is it still true? | NOT-REHEARSED | A tier 1 recovery runbook not rehearsed in a year | AMBER |
| Who answers for it | OWNER-LEFT | The owner has left | RED if it is a tier 1 service |
| Who answers for it | NO-OWNER | No owner | AMBER |
| What is on the page | SECRET-IN-PAGE | A password is written on the page | RED |
| What is on the page | BROKEN-LINK | Links that go nowhere | AMBER |
| What is on the page | MISSING-SECTION | No steps, no check, no way back or nobody to call | AMBER |
| What is on the page | DUPLICATE | Two current copies of the same runbook | AMBER |
| What is on the page | OLD-DRAFT | A draft nobody has touched in 60 days | AMBER |

The limits are this tool's example of an organisation's own, not a standard. [docs/data-format.md](docs/data-format.md)
has every rule, column, setting and how the score is calculated.

## Outputs

| File | What |
|---|---|
| `report.html` | Score with its trend, tiles, decisions, every finding by area, the services and the runbooks to act on |
| `runbook-pack.md` | One page for the review: result, decisions, red and amber findings, what to write, services, headlines |
| `runbooks.csv` | Every runbook with its service, tier, owner, dates, times used, broken links and findings |
| `services.csv` | Each service with its runbooks, whether it has a recovery one, its incidents and the minutes to restore |
| `to-write.csv` | The runbooks to write, in order, with the incidents and minutes behind each one |
| `review-calendar.csv` | Who reviews what and by when: the critical ones first, a few a week for each reviewer |
| `links.csv` | Every broken link with its runbook and owner |
| `findings.csv`, `actions.csv` | Every finding with severity, owner and due date; the same as actions with a reference and a done column |

## Try it

```bash
git clone https://github.com/inigogonzalezgarcia/82-runbook-freshness-review.git
cd 82-runbook-freshness-review
python -m runbookreview demo
```

Open `output/report.html` and `output/runbook-pack.md`.

### The demo data

The demo is a made-up coffee roaster, Fourth Coffee, with 58 cafés in Spain and Portugal, a head office in Madrid and a
roastery in Getafe, reviewing its runbooks on Thursday 24 December 2026 at 09:00: 58 current runbooks, 24 services (six
of them tier 1) and 36 incidents in the last 90 days.

Everything is fictional: the company, the people, the systems and the figures. The problems are placed on purpose:

- **Card payments:** on Saturday 12 December the payments stopped in every café. The runbook names a server retired in March, its owner has left, and the service took 94 minutes to come back. Twelve days later the page is the same.
- **Online orders:** five incidents and 390 minutes in 90 days, and no runbook, only a draft from August.
- **ERP:** in the recovery plan with no recovery runbook, only a draft from February by somebody who has left.
- **On the page:** the local administrator password of the tills; 15 links to a wiki that no longer exists; two current copies of the VPN runbook, one from April 2025.
- **After the changes:** 12 runbooks nobody has read since their service changed, and 11 past their review date.

The result: **RED**; 40 of 58 runbooks (69.0 %) with nothing to fix, 10.1 points up on the last review; three runbooks to
write, four that failed in whole or in part, nine with nobody to answer for them, 9 red and 20 amber findings and 6
decisions.

## Use it with your own data

1. Export the pages (read-only):
   ```bash
   export CONFLUENCE_URL=https://your-site.atlassian.net CONFLUENCE_USER=you@example.com CONFLUENCE_TOKEN=...
   python scripts/export_confluence.py --space OPS --label runbook --retired data/retired.csv --check-links --out data/
   ```
   For another wiki, or runbooks in Git or SharePoint, fill in `runbooks.csv` by hand or with your own script: only the
   title is needed to start.
2. Add the service and the type of each runbook, `services.csv` with their tiers, the incidents and the changes from your
   ticketing tool, and `settings.json` with your limits. Then build the outputs:
   ```bash
   python -m runbookreview review data/
   ```

The exporter is tested against a local copy of the API's answers, not against every site: compare a few rows with
Confluence before relying on it. [docs/runbook-review-runbook.md](docs/runbook-review-runbook.md) has the monthly cycle
and what to do with each finding.

The exports describe your services, their weak points and your people. Keep them inside your organisation:

- real files at the top level (`runbooks*.csv`, `services*.csv`, `incidents*.csv`, `changes*.csv`, `links*.csv`, `retired*.csv`, `settings.json`, `data/`) and the `output/` folder are excluded from Git by `.gitignore`;
- only the fictional files in `sample_data/` are committed;
- the exporter says whether a password seems to be on a page, never which one, and the token is read from the environment and never written to disk.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

GitHub Actions runs them on Python 3.10 and 3.12 on every push, checks that the committed sample data is what the simulator writes, and keeps the demo report and a screenshot as build artifacts.

13 tests: parsing; a good runbook with no findings; services with no runbook; a runbook that did not work, until it is corrected; changes and retired systems; review dates by tier; owners; what is on the page; due dates that skip holidays; other column names; the Confluence exporter against a local server; the demo end to end; and a deterministic demo.

## Next steps

- Add two fields to the incident form: the runbook used, and whether it worked.
- Add "does a runbook change?" to the change form, so the runbook is corrected with the change.
- Add runbooks to the leaver checklist, next to the accounts.
- Run it every month, and keep the score as `previous_score`.

## Background

Built from my work running IT services:

- writing runbooks and procedures, and training others in incident, change and release processes;
- process owner of incidents, changes (CAB) and problems;
- leading the technical response in major incidents, and the reviews afterwards;
- Confluence and Jira administration, and disaster recovery tests.

Written from scratch with fictional data; no employer data, systems or exports are used.

## Customisation and contact

Want this adapted to your environment? For example:

- your own tiers, limits, sections and owners;
- the export from SharePoint, ServiceNow Knowledge or a Git repository;
- the incidents and changes straight from your ticketing tool;
- the pack as a page in your wiki every month.

Get in touch:

- Website (contact form): [inigogonzalezgarcia.github.io](https://inigogonzalezgarcia.github.io/about.html#contacto)
- LinkedIn: [linkedin.com/in/igonzalez93](https://www.linkedin.com/in/igonzalez93)

## License

MIT
