# Sprint 4 daily log

## 2026-12-30 — PB15 system verification

- Created `feature/pb15-system-verification` from clean `main` at PB14 merge
  `392dc12`. Read approved DOC-07 V1.1 and DOC-09 V1.1 plus PB01–PB14
  evidence. DOC-07 PB15 is 8 SP and requires all core tests/NFRs or approved
  deviations; DOC-09 contains 27 core TCs, 10 NFR checks and 12 DQ rules.
- Verified raw workbook SHA-256 and size without re-parsing the workbook;
  source/staged manifest reconciliation is 1,067,371 rows, 0 invalid dates,
  604 populated date partitions across a 739-window calendar.
- Active development warehouse remained unchanged at 6,500 unique committed
  facts, GBP 115,936.6200 signed and checkpoint Dec 3, 2009.
- Fixture suites: PB04 2, PB05 7, PB06 Spark 10, PB10 units 6; isolated DB
  suites: PB07 6, PB08 2; PB09 DAG 1; PB10 current warehouse 8; API 26;
  frontend 19. Production build passed. Suites overlap; no aggregate test
  count is claimed.
- 50,000-row source-derived transform benchmark reconciled with 0 quarantine
  and took 4.752 s after Spark startup. DOC-09 sequential HTTP sample (25
  warmups +100 measurements) returned 125 HTTP 200 responses, API p50 19.03
  ms/p95 24.84 ms. SQL execution sample measured p50 0.165 ms/p95 0.204 ms.
  At this chronological entry, TN03/TN04 thresholds remained preliminary;
  the final acceptance entry below records the later explicit team confirmation.
- Live Chrome verification passed; zero normal-operation browser errors and
  all 15 page/viewport checks passed. PB15 screenshot captures live under
  [evidence](evidence/).
- Read-only test backup/restore in a disposable PB08 fixture DB restored six
  facts and GBP 64.1234 to a separate test database. No development data,
  migrations or checkpoint were changed.
- Full 739-window replay was not run. DOC-07/DOC-09 do not explicitly set
  this as a mandatory all-window acceptance count, while DOC-09 §1.3 does
  mention actual source backfill. Recorded as a Product Owner scope question.
  TN07 clean-host recreation remains partial. PB15 is not ready for
  acceptance; PB16 has not started. See [PB15 execution](pb15-execution.md)
  and [release readiness](release-readiness.md).

## Final PB15 verification

- Completed the December pilot and continued direct replay through May 28,
  2010. Stopped at the May 29 committed boundary and preserved the isolated
  volume and journals. Audited 216,258 source IDs, 216,257 accepted facts and
  one quarantined line.
- Verified pinned Python environments, Java 21, Airflow metadata and DAG
  import, fresh PostgreSQL migrations, Vue build, FastAPI/Nginx and Chrome
  connectivity from a fresh tree on this Mac.
- At this point in the chronological log PB15 awaited final review; the later formal acceptance entry below supersedes that status. [Final verification](final-release-verification.md)

- Diagnosed redundant coverage and chart work plus slow generic prepared
  plans. Repeated the exact expanded API benchmark after remediation.
  Final overall p95 was 458.33 ms. The isolated replay checkpoint was
  retained at May 29, 2010.

## Product Owner decision and acceptance status

- At this point in the chronological log, Product Owner acceptance and the
  bounded 179-window scope were recorded, while team target confirmation was
  still outstanding. This status was superseded by the final acceptance entry
  below; the earlier 0/13 and 80/93 counts are historical, not current.
- Full-history replay and other stated verification limitations remain
  unverified. No PB16 work was started.

## PB15 formal acceptance

- The Product Owner formally accepted PB15 for 8 SP and explicitly confirmed
  that all five Team 15 members approved the TN03/TN04 targets.
- Sprint 4 accepted progress is 8/13 SP. Overall core acceptance is 88/93 SP.
  PB16 remains pending at 5 SP.
- The 179-window bounded scope and all documented verification limitations
  remain unchanged. No PB16 work was started.

## 2026-12-30 — PB16 final delivery preparation

- Continued on `feature/pb16-final-delivery`, created from clean `main` after
  PB15 acceptance. Reviewed the accepted DOC-01/DOC-07/DOC-10 V1.2 baseline,
  DOC-02–DOC-06 and DOC-08–DOC-09 V1.1, all sprint acceptance and execution
  records, PB15 test/performance evidence, release risks, and available actual
  screenshots. No planning PDF, application behavior, schema, warehouse data,
  or replay checkpoint was changed.
- Prepared the academic report Markdown source and PDF, ten-slide editable
  PowerPoint with notes and PDF, timing/script, live demonstration guide,
  rehearsal checklist, final release checklist, and PB16 evidence. Report PDF
  opened as 16 pages with extractable text. PPTX archive passed integrity
  check, has ten slides and notes, and all ten rendered slides were reviewed.
  Presentation PDF opened as ten visual pages; its raster format is recorded.
- Initial attempt: PostgreSQL became healthy, but authentication failed with
  the available shared read-only role. The recovery in the next entry
  supersedes the connectivity status; the development warehouse remained
  unchanged.
- No actual team rehearsal, expanded-warehouse browser demonstration,
  submission deadline, or Sprint 4 ceremony was verified. PB16 remains
  pending Product Owner review at 5 SP; Sprint 4 remains 8/13 and overall
  core acceptance 88/93. No commit or push was made.

## 2026-12-30 — PB16 expanded demo recovery and final evidence checks

- Provisioned a separate least-privilege `retailinsight_pb16_demo` role for
  the PB16 profile. Kept the development warehouse and shared API role
  unchanged; the secret remains in an ignored mode-0600 local environment
  file.
- Started the expanded gateway on loopback port 8089. Readiness returned
  HTTP 200. Read-only SQL and all five analytics API routes reconciled against
  the preserved 179-window warehouse, including DQ11-clear metrics and
  product/date-filtered chart-to-KPI totals. No fact, migration or checkpoint
  changed.
- Browser verification and expanded-data screenshots remain pending because
  the browser-control bridge could not attach to Chrome. Older screenshots
  remain labelled as 6,500-fact development-warehouse evidence.
- Corrected report numbering/title metadata/page breaks and presentation
  slide 5 schema connectors and slide 8 performance target chart. Regenerated
  and checked the report/deck exports; final exact results are in
  [PB16 evidence](pb16-execution.md).
- No team rehearsal, attendance, or presenter confirmation is claimed. PB16
  remains pending Product Owner review; no commit or push was made.
