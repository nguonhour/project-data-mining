# RetailInsight final project acceptance report

## Current decision

This is a prepared acceptance report, not Product Owner acceptance of PB16 or
administrative project closure. PB01–PB15 are formally accepted. PB16 is
prepared for review and remains pending at 5 story points.

| Scope | Points | Status |
| --- | ---: | --- |
| Sprint 1 | 25/25 | Accepted |
| Sprint 2 | 29/29 | Accepted |
| Sprint 3 | 26/26 | Accepted |
| Sprint 4 through PB15 | 8/13 | Accepted |
| PB16 | 5 | Prepared; Product Owner acceptance pending |
| **Core total** | **88/93** | **94.6% accepted; PB16 pending** |

## Accepted bounded release evidence

The Product Owner accepted a bounded release with 179 of 739 historical
windows, 216,258 unique processed source rows, 216,257 accepted facts, one
quarantined cancellation sign conflict, GBP 3,917,643.5710 accepted signed
amount, and a May 29, 2010 checkpoint. The remaining 560 windows are deferred.
The amount is not labeled gross merchandise revenue. Full-history replay is
not claimed.

TN03 measured 4.752 seconds for 50,000 verified source rows after Spark
startup against the approved 300-second target. TN04 optimized overall p95 was
458.33 ms on the documented 216,257-fact local sample against the approved
3,000-ms target; all five API routes passed. Baseline overall p95 was
5,375.07 ms. The Product Owner confirmed that all five Team 15 members
approved the targets. Full-history, cold-start, concurrent and distributed
performance remain unverified.

## PB16 delivery gate

The editable report source, report PDF, editable PowerPoint, presentation PDF,
speaker script, live-demo guide, rehearsal checklist and release checklist are
prepared. The report PDF has been regenerated with corrected section numbering,
title metadata, page breaks and page numbering; the final page count and
extracted-text checks are recorded in PB16 execution evidence. The ten-slide
editable deck includes speaker notes; its PDF is ten pages and raster-based
from the reviewed slide renders. A separate read-only role restored the
expanded warehouse API at loopback port 8089 without changing the existing
development warehouse. Read-only PostgreSQL and live API results reconcile to
the accepted bounded release and DQ11-clear metrics. The five-page browser
walkthrough and expanded-warehouse screenshots remain unverified because the
local browser-control bridge could not attach to Chrome. Existing PB11–PB14
screenshots show only the 6,500-fact development database.

No rehearsal, team presenter agreement, lecturer submission date, formal Sprint
4 review/retrospective, or administrative closure is claimed. Product Owner
review and acceptance of PB16 are pending.
