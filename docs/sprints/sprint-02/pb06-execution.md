# PB06 — PySpark transformation and data quality

## Scope and evidence state

PB06 reuses the immutable PB04/PB05 Parquet date partitions for snapshot
`bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`. The
implementation is isolated to `pipeline/transform/`, uses attempt-scoped local
outputs, and does not publish to PostgreSQL or advance a durable checkpoint.
The runtime pin is in `requirements-pb06.txt`. The records below are updated
from execution evidence; missing values remain pending until verified.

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
| DQ11 | Product-code review/classification is deferred because the approved baseline contains no code list; codes are not silently reclassified. |
| DQ12 | Each batch must satisfy input = accepted + quarantined before artifacts are written. |

Sales amounts use Spark decimal arithmetic and `decimal(28,4)`. The clean
artifact carries the amount for exact report/reconciliation; PostgreSQL's
approved `retail_stage.accepted_line.sales_amount` is generated from quantity
and unit price, so a future PB08 loader must omit that artifact field when
inserting into SQL. Quantity and physical source row number are cast to SQL
`integer`; price is retained as `decimal(18,4)`, and event timestamps remain
timezone-naive `timestamp` as specified by DOC-05.

## Runtime and actual execution

| Check | Actual result |
| --- | --- |
| Branch base | `feature/pb06-pyspark-transformation` from merged `main` at `cd95620` (PB05 merge) |
| Host architecture / Python / Java | `arm64` / Python 3.12.12 / Temurin Java 21 |
| PySpark / Py4J | PySpark 4.0.3 / Py4J 0.10.9.9 in ignored `.venv-pb06/` |
| Populated input | `2009-12-01`, PB05-verified file `event_date=2009-12-01/part-0.parquet`, 3,223 input rows |
| Populated output | 3,223 accepted, 0 quarantined; `input = accepted + quarantined` passed |
| Populated classifications | 3,105 sale; 110 cancellation; 7 adjustment; 1 free/zero |
| Populated quality evidence | 71 potential duplicate-candidate rows retained; 916 missing-customer rows retained; signed amount across accepted classes `GBP 53,173.0300` |
| Populated row identity | 3,223 unique accepted IDs; exact ID set matched the selected input; no quarantine IDs |
| Empty batch | `2009-12-12`, 0 input, 0 accepted, 0 quarantined, reconciliation passed |
| Fixture tests | 7 passed with `unittest`; sale/cancellation, missing customer, required identifier, invalid timestamp/quantity/price, adjustment/free-zero, duplicate candidate, conflicting cancellation and empty batch assertions |
| Processing time | Populated 5.915 s; empty 4.158 s. Includes Spark startup, transformations and output writes, excludes the populated input checksum verification that precedes timing. |
| Populated attempt artifacts | `data/attempts/7219634dfbd662224fb724663cffa925aa79141b10ec030ba61b9b9075776408/fe00c7e0-20df-4e43-b595-f15d77781a28/` |
| Empty attempt artifacts | `data/attempts/36c7b90e917342ef58b55a00c31b41dfe4b921c0c33567bcae8c15c87afbfa81/3a41fa56-983f-48c0-826d-49136545b679/` |
| Durable checkpoint | Not advanced by PB06 |
| PostgreSQL / Airflow execution | Not performed in PB06 |

The populated run's deterministic batch ID matched PB05's batch window function.
The output manifest records the source partition manifest SHA-256 and, for each
selected Parquet file, the verified size, SHA-256 and row count.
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
fail the seven test cases.

## Acceptance review

Technical implementation evidence is complete for the requested fixture suite,
one populated day and one empty day. Full-history performance, invalid-date
partition processing, warehouse publication and Airflow execution remain
outside PB06. PB06 is ready for Product Owner review; Product Owner acceptance
is pending.
