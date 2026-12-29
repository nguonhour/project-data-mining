# PB06 — PySpark transformation and data quality

## Scope and evidence state

PB06 reuses the immutable PB04/PB05 Parquet date partitions for snapshot
`bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`. The
implementation is isolated to `pipeline/transform/`, uses attempt-scoped local
outputs, and does not publish to PostgreSQL or advance a durable checkpoint.
The runtime pin is in `requirements-pb06.txt`. Rule version `pb06-v1.2.0`
corrects DQ11 and retains the invalid-date partition runner and snapshot
reconciliation from v1.1.0. Earlier execution evidence is retained below.

## Rule dispositions

| Rule | PB06 disposition |
| --- | --- |
| DQ01 | Blank/missing invoice or stock code is quarantined with `DQ01_REQUIRED_IDENTIFIER`. |
| DQ02 | Missing timestamp is quarantined with `DQ02_INVALID_TIMESTAMP`; no date is invented. |
| DQ03 | Missing canonical quantity/price, or quantity outside PostgreSQL integer range, is quarantined with `DQ03_INVALID_NUMERIC`. |
| DQ04 | Missing customer is retained and flagged `DQ04_MISSING_CUSTOMER_RETAINED`; PB08 will map it to unknown customer key 0. |
| DQ05 | Missing description/country remains nullable; warehouse staging maps `country` to `country_name`. |
| DQ06 | Case-insensitive `C` invoice prefix sets the cancellation flag. |
| DQ07 | C-prefixed lines not having negative quantity and positive price are quarantined as a cancellation sign conflict. Non-C negative quantity or negative price is retained as `adjustment` and flagged for review. |
| DQ08 | Valid zero quantity or price is retained as `free_zero`, flagged, and excluded from positive merchandise revenue. |
| DQ09 | Exact business-field duplicate candidates are flagged and retained; no automatic deduplication occurs. |
| DQ10 | Invalid/duplicate stable row IDs fail the input gate. |
| DQ11 | Flag nonblank stock codes containing whitespace or symbols with `DQ11_PRODUCT_CODE_REVIEW`. Preserve the code and apply the existing validation rules to determine disposition. The flag signals review and leaves product category unresolved. |
| DQ12 | Each date or invalid-date partition must satisfy input = accepted + quarantined. PB05 snapshot partition totals must also equal the registered source total before a batch runs. |

Sales amounts use Spark decimal arithmetic and `decimal(28,4)`. The clean
artifact carries the amount for exact report/reconciliation; PostgreSQL's
approved `retail_stage.accepted_line.sales_amount` is generated from quantity
and unit price, so a future PB08 loader must omit that artifact field when
inserting into SQL. Quantity and physical source row number are cast to SQL
`integer`; price is retained as `decimal(18,4)`, and event timestamps remain
timezone-naive `timestamp` as specified by DOC-05.

## v1.2.0 policy and measured results

DOC-02 §4 calls for reviewing unusual codes or descriptions for possible fees
or non-merchandise. DOC-09 §3 requires a review flag and documented
classification without assuming product category. DOC-04 §4 requires exclusion
of unresolved non-merchandise candidates from merchandise metrics. The PB06
flag travels in `dq_reason` so downstream merchandise metrics can exclude
unresolved candidates. These documents do not require quarantine based on
stock-code format. [PB04 profiling](../sprint-01/pb04-dataset-profiling.md)
measured 202 rows across 10 codes using a whitespace or symbol screen. PB06
uses that screen as a review signal. Numeric, alphanumeric and letters-only
codes pass DQ11 format screening. No product code list is used.

| December 1, 2009 | Measured result |
| --- | --- |
| Batch reconciliation | 3,223 input = 3,223 accepted + 0 quarantined |
| DQ11 | 0 candidate rows across 0 distinct codes in this window |
| Sales | 3,105 rows, GBP 54,513.5000 |
| Cancellations | 110 rows, GBP −1,340.4700 |
| Adjustments and free/zero | 7 adjustment rows and 1 free/zero row, GBP 0.0000 in each class |
| Accepted signed total | GBP 53,173.0300 |
| Snapshot manifest | 1,067,371 dated + 0 invalid-date = 1,067,371 registered source rows |
| Processing time | 6.779 s, including Spark startup and writes, excluding input checksum verification |
| Attempt | `data/attempts/7219634dfbd662224fb724663cffa925aa79141b10ec030ba61b9b9075776408/233c3da9-90df-4e1a-8825-620a0f132132/` |

Ten fixture tests passed in 8.496 s. They verify that alphanumeric codes are
preserved and accepted, that ambiguous codes are flagged, and that an
independent invalid quantity still causes quarantine. An independent
Parquet check verified the exact union of output row IDs, no duplicate or
overlapping IDs, unchanged stock codes and source lineage, output checksums,
and exact decimal amounts. The approved staging precision remains
`decimal(18,4)` for unit price and `decimal(28,4)` for amount. The earlier
empty-window and invalid-date runs remain the real execution evidence for
those paths.

## Historical v1.0.0 and v1.1.0 execution

| Check | Actual result |
| --- | --- |
| Branch base | `feature/pb06-acceptance-review` from clean merged `main` at `61d772c` (PB06 merge) |
| Host architecture / Python / Java | `arm64` / Python 3.12.12 / Temurin Java 21 |
| PySpark / Py4J | PySpark 4.0.3 / Py4J 0.10.9.9 in ignored `.venv-pb06/` |
| Populated input | `2009-12-01`, PB05-verified file `event_date=2009-12-01/part-0.parquet`, 3,223 input rows |
| Snapshot partition reconciliation | Dated partitions 1,067,371 + invalid-date partition 0 = registered source 1,067,371; passed before each attempt |
| Populated v1.1.0 output | 3,223 input = 2,577 accepted + 646 quarantined; passed |
| Populated v1.1.0 classifications | Accepted: 2,498 sale; 73 cancellation; 5 adjustment; 1 free/zero |
| DQ11 v1.1.0 | The superseded digits-only rule quarantined 646 rows across 358 codes |
| Other accepted flags | 717 missing-customer rows; 63 duplicate-candidate rows retained; signed amount across accepted rows `GBP 39,944.3500` |
| Populated row identity | Accepted and quarantine IDs are disjoint; their union exactly matches all 3,223 source IDs |
| Empty dated batch | `2009-12-12`, 0 input = 0 accepted + 0 quarantined; passed |
| Invalid-date partition | PB05 reports 0 rows and no Parquet file; `invalid_date` runner executed and reconciled 0 = 0 + 0. A null-timestamp fixture is quarantined with DQ02. |
| Fixture tests | 9 passed with `unittest`; sale/cancellation, missing customer, required identifier, invalid timestamp/quantity/price, adjustment/free-zero, duplicate candidate, cancellation conflict, DQ11 quarantine, DQ12 mismatch gate, empty batch and deterministic identity |
| Processing time | Populated v1.1.0 6.897 s; empty dated 4.118 s; empty invalid-date 4.368 s. Includes Spark startup, transforms and writes; excludes populated input checksum verification. |
| Populated v1.1.0 attempt | `data/attempts/7219634dfbd662224fb724663cffa925aa79141b10ec030ba61b9b9075776408/9369fcce-78a1-46ea-b79d-de136b83b857/` |
| Empty invalid-date attempt | `data/attempts/eda1874ef23315302eb83b46d5703ea6ca599ec2c0e8472a1667cec87f7427d0/368de71c-e289-42e3-8eb9-e9ead1bd6bd2/` |
| Empty dated attempt | `data/attempts/36c7b90e917342ef58b55a00c31b41dfe4b921c0c33567bcae8c15c87afbfa81/3adbbc64-f644-4193-9c2c-03d64dadf6ca/` |
| Durable checkpoint | Not advanced by PB06 |
| PostgreSQL / Airflow execution | Not performed in PB06 |

The populated run's deterministic batch ID matched PB05's batch window function.
The output manifest records the source partition manifest SHA-256 and each
selected Parquet file's verified size, SHA-256 and row count.
The v1.0.0 run measured 3,223 accepted, 0 quarantined, signed amount `GBP
53,173.0300`, and 5.915 seconds before DQ11 screening existed. Its attempt
remains intact under rule version v1.0.0.
Both artifact manifests contain one clean and one quarantine Parquet file,
including schema-bearing empty quarantine output. The clean Parquet schema was
inspected with PyArrow: SQL-compatible fields include `quantity int32`,
`source_row_number int32`, `unit_price decimal(18,4)`, `sales_amount
decimal(28,4)`, `invoice_date timestamp`, boolean cancellation flag and text
classification. The clean artifact also retains `source_values_json`,
`event_date` and `duplicate_frequency` as lineage/quality extras. The SQL
generated `sales_amount` column must be omitted by the later warehouse insert.

`data/attempts/` and `.venv-pb06/` were confirmed ignored by Git. The local
Spark gateway required loopback socket permission in this environment. Spark
reported a missing optional native Hadoop library and used its built-in Java
implementations; the run completed successfully. PySpark's local socket
teardown emitted Python `ResourceWarning`s during fixture tests; they did not
fail the nine test cases.

## Acceptance review

The Product Owner formally accepted PB06 rule version `pb06-v1.2.0` on
2026-12-29. PB06 earns 8 accepted story points. Sprint 2 stands at 8 of 29
accepted points, and the core project stands at 33 of 93. The acceptance branch
awaits commit and merge. PB04's snapshot-level DQ11 candidates remain subject
to manual review before inclusion in merchandise metrics.
