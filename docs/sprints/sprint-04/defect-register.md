# PB15 defect and limitation register

No critical or high product defect was found in the bounded test scope.
Historical verification failures and issues are retained below rather than
erased. No approved KPI, data-quality policy or warehouse schema changed.

| ID | Severity / type | Finding | Resolution / status |
| --- | --- | --- | --- |
| PB15-T01 | Test harness / low | Initial all-unit discovery used `.venv-pb06`, which lacks PyArrow/openpyxl; Spark gateway loopback was sandbox-blocked. | Reran source/replay/analytics in `.venv`, Spark tests in `.venv-pb06` with local socket access; all successful suite results recorded. Not a product defect. |
| PB15-T02 | Test harness / low | Initial PB10 warehouse integration was skipped because child Docker inspection lacked daemon permission. | Reran with approved local Docker access; 8/8 passed. Not a product defect. |
| PB15-L01 | Approved scope limitation | Full 739-window replay and full-history row-ID/amount reconciliation not run. | Product Owner approved bounded 179-window release scope; 560 windows deferred with resumable progress preserved. Full-history verification is not claimed. |
| PB15-L02 | Resolved for approved local scope | TN03/TN04 target values required team confirmation. | Product Owner explicitly confirmed all five team members approved the targets. TN03 measured 4.752 s; TN04 optimized overall p95 458.33 ms, all five routes ≤3,000 ms. Earlier baseline and limited sample remain recorded in the performance report. |
| PB15-L03 | Release evidence / open | TN07 clean-host recreation of all pinned runtimes was not performed. | Fresh isolated PostgreSQL migration/setup was exercised and current service health passed. Full clean-machine bootstrap/replay remains unverified. |
| PB15-L04 | Release evidence / open | Midnight UTC schedule configured, but prior evidence has no observed normal daily trigger. | Retained as configured-but-unobserved. PB09 demo schedule was observed; no system clock manipulation used. |
| PB15-L05 | Scope limitation | Full-history runtime and distributed deployment are not established. | No extra full replay or distributed infrastructure added. Report as unverified. |

No generated data, credentials or database volumes were deleted. PB15 used
separate disposable test databases and preserved the accepted development
warehouse checkpoint.

## Final verification disposition

- PB15-L01 is an accepted scope limitation: the isolated replay completed 179
  windows with exact reconciliation and a resumable checkpoint; the Product
  Owner approved deferring the remaining 560 windows.
- TN07 now has a passing fresh checkout on the existing Mac. The first
  Java probe used Java 25 and Spark failed at startup. Java 21 resolved it.
  Independent machine setup and cold Docker image build remain unverified.
- No additional high or critical application defects were observed in the
  completed replay and clean environment. Team target approval is recorded;
  midnight execution remains unobserved as described in the release checklist.

- PB15-L02 now includes a measured TN04 deviation. The broad-range sample
  reached 5,375.07 ms overall p95 against the proposed 3-second target.
  Overview and Sales Trend exceeded the threshold individually. Release
  needs performance remediation and retest or explicit approval of a
  documented deviation. [Performance report](performance-report.md)

## TN04 remediation result

The measured broad-range TN04 deviation is resolved for the recorded local
scope. Final overall p95 was 458.33 ms and all five routes met the 3-second
target. The baseline and intermediate SQL-only retest remain in the
[performance report](performance-report.md). Full-history performance
remains open because 560 historical windows are pending.
