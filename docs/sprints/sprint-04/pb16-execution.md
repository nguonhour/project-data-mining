# PB16 — final academic deliverables and release preparation

## Status

PB16 is prepared for Product Owner review and is **not accepted**. Work is on
`feature/pb16-final-delivery`. No commit, push, merge, tag, PB16 acceptance,
warehouse write, migration change, or checkpoint change was performed.

## Deliverables

| Deliverable | File | Verification |
| --- | --- | --- |
| Editable academic report source | [final-report.md](../../release/final-report.md) | DOC-10 V1.2-aligned content; includes the accepted scope, methods, quality rules, evidence, limitations and appendices. |
| Final report PDF | [RetailInsight_Final_Report.pdf](../../release/RetailInsight_Final_Report.pdf) | PDFKit opened the regenerated 19-page PDF and extracted 27,460 text characters. Title metadata, TOC, numbered headings, appendix breaks and footer page labels were checked. |
| Editable ten-slide presentation | [RetailInsight_Presentation.pptx](../../release/RetailInsight_Presentation.pptx) | Ten slides and ten speaker-note parts; ZIP integrity checked; slide 5 star-schema connectors and slide 8 performance scale corrected and rendered. |
| Presentation PDF | [RetailInsight_Presentation.pdf](../../release/RetailInsight_Presentation.pdf) | Ten pages. Export is raster-based from final slide renders; the PPTX is the editable and text-accessible presentation source. |
| 15-minute script | [presentation-script.md](../../release/presentation-script.md) | Planned duration remains 15:00, including the 4:15 demonstration; presenter assignments remain proposals. |
| Demo guide | [live-demo-guide.md](../../release/live-demo-guide.md) | Startup, data-scope checks, no-write controls, fallback, actual API results and manual browser walkthrough are documented. |
| Rehearsal checklist | [rehearsal-checklist.md](../../release/rehearsal-checklist.md) | Actual rehearsal and attendance remain pending. |
| Final release checklist | [final-release-checklist.md](../../release/final-release-checklist.md) | Records verified API/SQL evidence, browser gap, limitations and pending acceptance. |
| Acceptance handoff | [final-project-acceptance.md](../../release/final-project-acceptance.md) | PB16 is pending; no administrative closure is asserted. |

## Expanded warehouse connectivity and data evidence

The PB16 profile now uses the preserved external volume
`retailinsight-pb15-backfill-pilot_warehouse`. A separate local role,
`retailinsight_pb16_demo`, was provisioned with no superuser, database-create,
role-create or replication privileges, no role memberships, default
read-only transactions, and SELECT access only to the approved three
analytical views and three control tables. Metadata checks also confirmed no
SELECT on `retail_dw.fact_sales` and no INSERT on any checked relation. Its
password is in the ignored local file `infra/backend/.env.pb16-demo` (mode
0600); no secret value is recorded here. The original development warehouse
and its shared API role were left unchanged. PostgreSQL volume contents, facts,
migrations and checkpoints were not modified.

The expanded loopback gateway is `http://localhost:8089`. The readiness route
returned HTTP 200. Read-only queries and live API responses confirmed:

| Measure | Verified result |
| --- | ---: |
| Committed historical windows | 179 / 739 |
| Processed source rows | 216,258 |
| Accepted facts | 216,257 |
| Quarantined source rows | 1 |
| Accepted signed amount | GBP 3,917,643.5710 |
| Latest committed historical date | 2010-05-28 |
| Next checkpoint | 2010-05-29 |
| Unprocessed windows | 560 |

The amount above is the signed amount of all accepted facts; it is not
merchandise revenue. DQ11 verification found 216,196 clear facts, 61
unresolved review-flagged facts and zero unknown statuses. DQ11-clear
merchandise metrics were 209,477 sale lines, 8,591 orders, gross
GBP 4,195,183.5210, cancellation amount GBP 219,109.9400, and net
GBP 3,976,073.5810. Unresolved flagged facts remain available for
reconciliation and review but are excluded from merchandise KPIs.

For product `85123A` over `[2009-12-01, 2010-05-29)`, the API and direct SQL
reconciled at 1,565 sale lines, 27,961 sale units, GBP 76,127.9100 gross,
GBP 433.7000 cancellation amount, and GBP 75,694.2100 net. The all-product
five-route API responses returned HTTP 200. For the two-day range
`[2009-12-01, 2009-12-03)`, the same product produced GBP 2,656.4100 gross
and GBP 2,653.4600 net. Daily chart sums matched the corresponding overview
totals for both filtered and unfiltered API requests. Historical coverage
reported 142 processed dates, 37 processed-empty dates and 560 not-processed
dates; these are warehouse-wide ingestion states, not product-filter-specific
coverage.

Browser verification of all five pages, interactions, and expanded-data
screenshots is **not complete**. The browser skill client could not attach to
Chrome because its privileged native pipe bridge was unavailable. API
verification is not a substitute for visual/browser verification. Existing
PB11–PB14 screenshots are from the separate 6,500-fact development database
and must not be presented as expanded-warehouse UI evidence. The manual
walkthrough and screenshot capture steps are in the demo guide.

## Document and presentation corrections

### Overview chart correction during manual acceptance

The tester's Chrome screenshot from port 8089 showed overlapping date labels
on the Overview chart. The chart now limits visible labels based on plot width
and sizes the gross and net bars to fit each daily group. A readout below the
chart shows exact gross and net values for the selected date. The chart supports
pointer selection and a date dropdown. The production build passed in the
pinned Node container and the gateway served the new bundle. The live API
returned GBP 54,513.5000 gross and GBP 53,173.0300 net for December 1, 2009
with the full committed date range and no product filter. The tester's updated
Chrome screenshot shows readable labels and an April 27 readout matching the
live API. TC01 passed. See the [manual testing record](pb16-manual-testing.md).

The report source uses one automatic section-numbering scheme, adds the
institution, course, lecturer and five team members to the title metadata,
and inserts page breaks before the contents and appendices. The PDF export
was regenerated and inspected: it has 19 pages and 27,460 extracted text
characters. The contents occupies one page after the title; sections use
single automatic numbering, references and appendices begin on dedicated
pages, and custom page labels are present. The editable deck remains ten slides with
ten speaker notes. Slide 5 now connects all four dimensions to the fact table;
slide 8 aligns the route bars and places the 3,000 ms target at the correct
position on the 0–6,000 ms scale. The presentation PDF was regenerated from
the final reviewed slide renders; it has ten pages and is raster-based.

## Scope and limitations

- Full source: 1,067,371 rows; accepted bounded release: 179 of 739 windows.
- Expanded warehouse: 216,257 accepted facts; original development warehouse:
  6,500 facts.
- Processing is scheduled historical batch processing, not real-time
  transaction ingestion.
- Accelerated Airflow scheduler-triggered demonstration is verified;
  ordinary midnight execution is unobserved.
- Full-history replay, full-volume performance, independent-host setup,
  cold-start, concurrent and distributed performance remain unverified.
- Forecasting remains deferred. The official submission date, actual team
  rehearsal and presenter confirmation remain pending.

## Verification and handoff

Final file checks, PDF/PPTX checks, local Markdown-link checks, secret
exclusion checks and `git diff --check` are recorded in the final response
and release checklist. PB16 remains 5 SP pending Product Owner acceptance;
accepted core progress remains 88/93 SP and Sprint 4 remains 8/13 SP.

During manual TC03, the tester supplied a Sales analytics screenshot showing
overlapping daily date ticks and a chip for every date/value. The trend chart
was corrected to decimate daily axis labels, remove the long all-date value
list, and provide an exact selected-period value readout with hover and direct
selection. At the tester's request, it now renders gross and net sales together
as paired bars and shows both exact amounts in the selected-period readout. The
measure toggle was removed. The pinned Node production build completed, and
the local gateway was rebuilt without restarting the warehouse services.
Gateway readiness is healthy and both read-only monthly trend endpoints return
the six expected periods and amounts. TC03 browser acceptance remains pending
the tester's review of this latest paired-bar design and screenshot; this
correction is not recorded as a test pass.
