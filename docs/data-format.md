# Data format

Put the files in one folder and run `python -m runbookreview review <folder>`. Only `runbooks.csv` is required. Column
names are forgiving (the alternatives in `runbookreview/model.py` are accepted, any order, comma or semicolon, UTF-8 or
UTF-16). Dates: `2026-12-24`, `2026-12-24 09:00` or `24/12/2026 09:00`.

## runbooks.csv (required)

One row per runbook, drafts and archived ones included.

| Column | Example | Notes |
|---|---|---|
| `ID`, `Title` | `RB-001`, `Card payments down` | One of the two is enough |
| `Service` | `Card payments` | As in `services.csv`. A runbook with no known service counts as tier 3 |
| `Type` | `Incident`, `Recovery`, `Maintenance`, `Access`, `Procedure` | Free text is mapped to one of these |
| `Owner`, `OwnerStatus` | `Payments team`, `Active` | `Left`, `Inactive` or `Closed` count as gone |
| `Status` | `Current`, `Draft`, `Archived` | Empty: current |
| `LastUpdated`, `LastReviewed`, `LastTested` | `2026-10-06` | The latest of an update and a review counts as the last time somebody read it |
| `Sections` | `Steps;Verify;Rollback;Escalation` | `;`-separated headings, mapped to the parts below. Without the column, the parts are not checked |
| `Systems` | `PAYGW-01;PAYGW-DB` | The systems it names, compared with `retired.csv` |
| `HasSecret` | `Yes` | Whether a password is written on the page. Never write the password here |
| `URL` | | |

The parts: `when` (when to use it), `steps`, `verify` (how to check it worked), `rollback` (how to go back) and
`escalation` (who to call). `needed_sections` says which ones are required, and `section_types` in which types.

## services.csv

`Service`, `Tier` (1 is critical; `Critical`, `High` and `Low` also work), `Owner`, `NeedsRecovery` (`Yes` when it is in
the recovery plan).

## incidents.csv

`Opened`, `Incident`, `Service`, `Priority`, `Runbook` (the ID or the title of the one used; empty if none), `Result`
(`Worked`, `Worked in part`, `Did not work`) and `Minutes` to restore. Only the last `incident_days` count.

## changes.csv

`Date`, `Change`, `Service`, `Title`, `AffectsRunbooks`. A change with `No` is ignored; an empty value counts as `Yes`.

## links.csv and retired.csv

`links.csv`: `Runbook`, `Target`, `Status`. Codes 404, 410 and 5xx, and words such as `broken`, `not found` or
`unreachable`, count as broken; 401 and 403 do not, because they often mean that the page asks for a sign-in.
`retired.csv`: `System`, `Retired` (the date, optional).

## settings.json

| Setting | Default | Meaning |
|---|---|---|
| `organisation`, `review` | | Name and the date and time of the review |
| `review_days` | 1: 180, 2: 365, 3: 545 | How often a runbook is read, by the tier of its service |
| `test_days` | 365 | Recovery runbooks of tier 1 services rehearsed this often |
| `draft_days` | 60 | A draft untouched for longer is finished or deleted |
| `incident_days`, `incident_min` | 90, 3 | The window for incidents; how many make a service need a runbook whatever its tier |
| `reviews_per_week` | 2 | How many the calendar gives each reviewer a week |
| `needed_sections`, `section_types` | steps, verify, rollback, escalation; recovery, incident, maintenance | |
| `holidays` | | Due dates skip them, and the weekends |
| `score_amber`, `score_red`, `previous_score` | 90, 70 | |
| `owners` | | Who each kind of finding goes to when the service has no owner |

## Rules

| Code | Red when | Otherwise |
|---|---|---|
| NO-RUNBOOK | tier 1 | amber, with `incident_min` incidents or more |
| NO-RECOVERY | tier 1 | amber |
| DID-NOT-WORK | it did not work | amber when it worked in part. Clears when the runbook is updated after the day of the incident |
| RETIRED-SYSTEM | tier 1 | amber |
| CHANGED-SINCE, NOT-REVIEWED, NOT-REHEARSED | | amber |
| OWNER-LEFT | one of the runbooks is of a tier 1 service | amber |
| SECRET-IN-PAGE | always, drafts included | |
| NO-OWNER, BROKEN-LINK, MISSING-SECTION, DUPLICATE, OLD-DRAFT | | amber |

The **score** is the share of current runbooks with no finding. The result is red with any red finding or a score below
`score_red`, amber with any amber finding or a score below `score_amber`, and green otherwise.
