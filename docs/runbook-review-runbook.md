# Runbook review runbook

## When to use it

Every month, the first week, and after every major incident.

## Steps

1. **Export** the pages, the incidents and the changes of the period, and run the review.
2. **The same day:** any password on a page. Change it first, then remove it from the page and from its history.
3. **In three days:** the runbooks that did not work. Correct them with the engineer who was on call.
4. **In the review (30 minutes):** the decisions, one owner each, and the list of what to write.
5. **Send** `review-calendar.csv` to the reviewers: two a week each, the critical ones first.

## Verify

The finding is gone in the next run. A runbook that did not work clears only when the page has been updated after the
incident.

## Rollback

The review changes nothing. If a corrected runbook turns out worse, the wiki keeps the previous version.

## Escalation

A tier 1 service with no runbook two reviews in a row goes to the head of IT operations.

## What to do with each finding

| Code | Usual cause | What to do |
|---|---|---|
| NO-RUNBOOK | The same person always fixes it | Write it with them after the next incident; have somebody else follow it |
| NO-RECOVERY | The plan says "restore the service" and nothing else | Write it before the next DR test, and use the test to correct it |
| DID-NOT-WORK | The incident was closed and the follow-up was not | Correct it, and link the correction to the incident |
| RETIRED-SYSTEM | The decommissioning change did not include the documentation | Search the wiki for the name, not only the runbooks |
| CHANGED-SINCE | The change form does not ask about runbooks | Add the question to the form |
| NOT-REVIEWED | Nobody has the job | A few a week, in the calendar |
| NOT-REHEARSED | The DR test uses the person who wrote it | Give it to somebody who did not |
| OWNER-LEFT, NO-OWNER | Pages belong to people | Owners are teams; add runbooks to the leaver checklist |
| SECRET-IN-PAGE | It was quicker that night | Change it, keep it in the vault, and link to the vault |
| BROKEN-LINK | The wiki was migrated | One search and replace |
| MISSING-SECTION | Written in a hurry | How to check it worked and how to go back, before anything else |
| DUPLICATE | Written again because nobody found the first one | Keep one and archive the other |
| OLD-DRAFT | Started and never finished | Publish or delete |
