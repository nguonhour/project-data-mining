# PB15 test traceability matrix

Status reflects current and carried-forward measured evidence; historical
Product Owner acceptance remains the authority for PB01–PB14. “Pass” does not
expand evidence beyond the documented fixture or actual data slice.

| DOC-09 ID | Scope | Status | Evidence |
| --- | --- | --- | --- |
| TC01 | Workbook sheet/header mapping and schema rejection | PASS | [PB03 acquisition](../sprint-01/pb03-dataset-acquisition.md); [PB04 profile](../sprint-01/pb04-dataset-profiling.md) |
| TC02 | Immutable workbook, checksum and repeated acquisition | PASS | PB03 records unchanged source and deterministic same-snapshot acquisition; PB15 rechecked actual SHA-256/size in [execution](pb15-execution.md) |
| TC03 | Successive windows, empty window and exhaustion | PASS, bounded | [PB05 replay](../sprint-01/pb05-batch-replay.md); [PB09 scheduler/replay](../sprint-02/pb09-execution.md); fixture recovery in PB08/PB09 |
| TC04 | Run metadata and failed checkpoint behavior | PASS | PB05 replay logs and [PB09 task/recovery evidence](../sprint-02/pb09-execution.md) |
| TC05 | Required fields, invalid timestamps, quantity and price | PASS, fixtures | [PB06 transform](../sprint-02/pb06-execution.md); 10 current Spark tests |
| TC06 | Valid/missing customer and optional fields | PASS | PB06 and [PB08 publication](../sprint-02/pb08-execution.md); current warehouse unknown-customer mapping |
| TC07 | Duplicate candidates and repeated source IDs | PASS | PB06 duplicate preservation; PB07 uniqueness; PB08 idempotence/retry; 50k benchmark retained 1,053 candidate rows |
| TC08 | Cancellation, adjustment and sign conflict | PASS | PB06 fixtures and current PB06/PB08 rule evidence |
| TC09 | Decimal signed amount arithmetic | PASS | PB06 decimal fixtures; PB07 precision; PB08/PB10 exact reconciliation |
| TC10 | Source, dated/invalid-date and accepted/quarantine counts | PASS, manifest and bounded attempts | PB03/PB04/PB05 manifests; PB06 DQ12; 50k benchmark reconciled 50,000 = 50,000 + 0 |
| TC11 | Migration, dimensions and unknown members | PASS | PB07 execution and 6 current isolated DB tests |
| TC12 | Fact grain, constraints, generated decimal and FKs | PASS | PB07 execution; current isolated migration/catalog suite |
| TC13 | Publication idempotence and rollback | PASS, fixture + bounded real batch | PB08 evidence; 2 current isolated publication tests and PB15 backup/restore check |
| TC14 | Product/country/date analytical grouping | PASS | PB10 direct-query evidence; 8 current read-only warehouse integration tests |
| TC15 | Summary and distinct KPI reconciliation | PASS | PB10 evidence; PB11–PB14 API tests and direct fact checks |
| TC16 | Overview revenue and freshness | PASS, published dates | PB11 and current Chrome screenshots |
| TC17 | Distinct qualifying orders | PASS | PB11 and PB10 query tests |
| TC18 | Distinct known customers / privacy | PASS | PB11; current API privacy/read-only regression tests |
| TC19 | Daily/monthly trend and empty coverage | PASS | PB12; API regression and browser checks |
| TC20 | Product units/ranking/ties | PASS | PB12 direct query and deterministic ordering tests |
| TC21 | Country and Unknown semantics | PASS | PB12 country fixture and direct-query tests |
| TC22 | Cancellation count/amount/share | PASS | PB13 TC22 fixture and direct PostgreSQL checks |
| TC23 | Shared filters/reset/invalid/empty | PASS | PB14; 26 backend tests, 19 frontend tests and live browser script |
| TC24–TC28 | Optional forecasting | NOT RUN | Optional scope; not started before core PB15 gate. PB16 must state final inclusion/deferment; no model claims. |
| TC29 | Airflow run and batch records | PASS, bounded runs | Accepted PB09 manual and scheduler-triggered evidence |
| TC30 | DQ report counts/flags/reconciliation | PASS, fixtures and bounded data | PB06/PB09 evidence; 50k PB15 reconciliation |
| TC31 | Failed stage/publish and new-attempt retry | PASS, fixture | PB08/PB09 rollback/retry evidence and current isolated PB08 suite |
| TC32 | Controlled error and privacy-safe logs | PASS, fixture/bounded | PB09 failure evidence and PB11 API sanitized-error/security tests |

## NFR01–NFR10

| NFR | Status | Observed evidence / remaining qualification |
| --- | --- | --- |
| TN01 | PASS, bounded | 6,500 active facts have 6,500 unique row IDs; per-batch manifest/staging/fact exact reconciliation in PB08/PB09. Full source-to-fact equality is not claimed. |
| TN02 | PASS | Failed publication did not advance checkpoint; same logical batch retry and duplicate prevention verified in PB08/PB09. |
| TN03 | PASS against approved local target | 50,000 actual source-derived rows transformed/written in 4.752 s after startup. Multi-date sample, not one daily production batch. Product Owner confirmed all five team members approved the 300 s target. |
| TN04 | PASS on expanded local scope | Final p95 458.33 ms on 216,257 facts with 100 sequential measurements and 125/125 HTTP 200 including warmups. Baseline p95 5,375.07 ms. [Performance report](performance-report.md) |
| TN05 | PASS | Current browser verified five pages, filters/states, desktop and 15 mobile viewports; screenshots retained under `evidence/`. |
| TN06 | PASS, local | No committed/staged secrets; DB has no host port; gateway loopback-only; API read-only permission, parameterization, sanitization and privacy tests pass. |
| TN07 | PASS on existing host | Fresh tree, pinned environments, Java 21, Airflow metadata/DAG import, fresh PostgreSQL volume, Vue build, API/Nginx and live Chrome passed. Independent machine and cold Docker build were outside scope. |
| TN08 | PASS, bounded | PB09 task/run, attempt, timing, count and failure records are documented; Airflow failure and retry evidence retained. |
| TN09 | PASS | Raw workbook checksum/size reverified; PB06 rule version and DQ dispositions are traceable; generated data remains ignored. |
| TN10 | PASS, local ARM64 | Fresh isolated PostgreSQL test plus active API/gateway run on `linux/arm64`; API healthy, Nginx loopback bind; DB port unpublished. |

The exact DOC-09 release gate requires evidence for all 27 core cases and
TN01–TN10, or recorded approved deviations, and no unresolved critical/high
defects. PB15 acceptance and approved scope dispositions are recorded in the
[release readiness checklist](release-readiness.md).

Final follow-up extends TC03, TC10, TC13, TC30 and TN01 to 179 contiguous
windows, including 37 empty windows and one quarantined source line. Exact
ID and accepted amount reconciliation passed for that scope. Snapshot
exhaustion is supported by the existing fixture evidence and remains
unverified for the full historical snapshot. TC29 retains the verified PB09
demo scheduler result. Normal midnight scheduling remains unobserved.
[Final verification](final-release-verification.md)

Remediation regression coverage includes six PB10 unit tests, nine live
analytical SQL tests, 26 FastAPI tests, 19 frontend tests, the Vue production
build, and 15 Chrome mobile page and viewport combinations. Direct expanded
SQL checks matched every chart day for the unfiltered and 85123A scopes.
All 20 captured API responses before and after remediation matched across
the five routes. The samples covered unfiltered, filtered, partial coverage
and no-match requests. [Remediation decision](../../decisions/pb15-analytics-performance.md)


The Product Owner explicitly confirmed all five Team 15 members approved the TN03/TN04 performance targets. PB15 is accepted for 8 SP under the bounded scope.
