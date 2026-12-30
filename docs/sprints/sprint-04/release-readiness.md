# PB15 release readiness checklist

DOC-07 §5.1 requires an evidence-backed test matrix, actual reconciliation,
documented defects/NFR deviations and reproducible local setup. DOC-07 §7.3
requires evidence for all 27 core functional cases and 10 NFRs or explicitly
approved deviations, no unresolved critical/high defects, and actual source,
warehouse, dashboard, report and demo evidence. DOC-09 §9.3 requires the
core TC set and TN01–TN10, source/data reconciliation, backup/recovery and
local deployment checks.

| Gate | Status | Evidence or open item |
| --- | --- | --- |
| 27 core tests TC01–TC23, TC29–TC32 | PASS on recorded bounded/fixture scopes | [Traceability matrix](test-traceability.md); no test result implies full-history processing. |
| Optional ML TC24–TC28 | Not run; outside PB15 core release | PB16 must record final inclusion/deferment after core gate; no ML work started. |
| TN01 row-ID/count/signed-money reconciliation | PASS, bounded | 179-window audit matched 216,258 unique source IDs to 216,257 unique accepted facts and one quarantine. Full snapshot reconciliation remains open. |
| TN02 failure/retry/checkpoint | PASS | Isolated PB08/PB09 failure, retry and recovery evidence. |
| TN03 50k ETL performance | PASS: 4.752 s against the approved 300 s local target | [Performance report](performance-report.md). Sample spans multiple source dates and excludes publication. |
| TN04 API p95 | PASS on verified expanded scope | Final p95 458.33 ms over 100 sequential measurements on 216,257 facts. All five routes met 3 s and all 125 responses including warmups returned HTTP 200. Prior samples are preserved. [Performance report](performance-report.md) |
| TN05 UI/browser states | PASS | Current Chrome script, all five pages, 15 mobile combinations and screenshots. |
| TN06 secret/security/privacy | PASS in local scope | No tracked/staged secrets; read-only API role, SQL parameterization, sanitized error and loopback-only gateway. PostgreSQL not host-published. |
| TN07 reproducible setup | PASS on existing host | Fresh Git tree, pinned environments, PostgreSQL volume, Vue build, FastAPI/Nginx and Chrome verified. Independent machine setup remains unverified. |
| TN08 monitoring/log evidence | PASS, bounded | PB09 actual run/task/failure records; no claim of full-history operational behavior. |
| TN09 immutable source and version audit | PASS | PB15 recomputed raw checksum/size; staged manifest totals and PB06 v1.2.0 lineage recorded. |
| TN10 architecture/service startup | PASS, local ARM64 | PostgreSQL/API/Nginx images inspected as linux/arm64; API healthy; only gateway binds host loopback. |
| Critical/high defects | None observed in bounded test scope | Open verification gaps are listed in [defect register](defect-register.md), not presented as fixed. |
| Backup/recovery | PASS on isolated fixture DB | Custom-format backup restored to a separate disposable DB; six facts and amount matched; PB08/PB09 failure recovery also passed. |
| Full-history replay | Partial, 179/739 windows | Source through May 28 reconciled exactly. Isolated checkpoint May 29, 2010, unexhausted. Request approval for bounded scope if the remaining 560 windows are deferred. |
| Full-history/system performance | Unverified | Current benchmark is a 50k transform sample and bounded API/real-batch timings only. |
| Midnight daily scheduler | Configured, not observed | Demo schedule was observed; normal midnight trigger remains unverified. |
| Final report/demo | PB16 pending | No PB16 implementation started. |

## PB15 acceptance decision

PB15 is accepted by the Product Owner for 8 SP. The Product Owner confirms
that all five Team 15 members approved the TN03 and TN04 targets. The bounded
179-window replay scope and same-host TN07 verification are accepted for this
local release; the remaining 560 windows are deferred. The accelerated
scheduler-triggered demonstration is accepted, while midnight execution is
unobserved. Full-history, cold-start, concurrent and distributed performance
remain unverified. PB16 remains pending at 5 SP. No administrative Sprint 4
closure ceremony is asserted.
