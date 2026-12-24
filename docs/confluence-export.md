# Exporting from Confluence Cloud

`scripts/export_confluence.py` writes `runbooks.csv` and `links.csv` from one or more spaces. It uses the REST API v2 and
changes nothing: every request is a GET, except the lookup of the owners, which the API only offers as a POST.

## Before you start

- A user who can only read the spaces, and an API token of that user. What the user cannot see is not exported.
- A label on the runbooks (`runbook`, for example) if the space holds other pages too.
- `retired.csv` with the names of the systems that no longer exist, from the CMDB or the last decommissioning changes.

## What it fills in

| Column | From |
|---|---|
| `ID`, `Title`, `URL` | The page |
| `Owner`, `OwnerStatus` | The owner of the page, and whether the account is active |
| `LastUpdated` | The date of the last version. Moving a comma counts as an update: `LastReviewed` is for real reviews |
| `Sections` | Every heading of the page, mapped by the review |
| `Systems` | The names of `retired.csv` that appear in the page, code blocks included |
| `HasSecret` | `Yes` when the page has something like `password: ...`. The value is never printed or saved |
| `links.csv` | Web links, with their status if you use `--check-links`; links to pages that are not in the spaces you exported, to check by hand |

## What you add

- `Service` and `Type`, once: after that, a label for each saves the work.
- `LastReviewed` and `LastTested`. A table at the top of each page, or two labels with the date, is enough.
- A look at every page with `HasSecret` = `Yes`: some will be examples. The pattern misses passwords written in other
  ways, so a `No` is not a guarantee.

`--check-links` sends a HEAD request to every web link from the machine where you run it, without the Confluence
credentials. Run it from inside the network if the runbooks link to internal pages.
