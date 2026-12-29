# PB07 PostgreSQL warehouse execution

## Runtime and migration

On 2026-12-29, `feature/pb07-postgresql-warehouse` branched from clean
`main` at `9b5b987`, the PB06 acceptance merge. DOC-04, DOC-05, DOC-06
and DOC-09 informed the runtime, warehouse contract and fixture checks.
The executable `001_initial_schema.sql` is byte-identical to the DOC-05
companion SQL. Its SHA-256 is
`dc115c232d8cf6dc95c3c0b3767d68eb3f0f3e3d664131afcfe186d90d088214`.

| Check | Observed |
| --- | --- |
| Host and Compose | Apple Silicon `arm64`, Docker Compose v5.8.1 |
| Image | `postgres:18.7-bookworm`, inspected as `linux/arm64` |
| Image repository digest | `sha256:d010eedf02d9fddccef1645e12d6ea4154b2b412606e130bc2149740613fcbc0` |
| Running server | PostgreSQL 18.7, Debian build `18.7-1.pgdg12+5`, `aarch64-unknown-linux-gnu`. Container `uname -m` returned `aarch64`. |
| Health and connection | Compose reported healthy. Its health check authenticated over TCP and executed `SELECT 1`. The wrapper returned the server version over the same connection. |
| Initial migration evidence | Ran 001 unchanged on fresh disposable Compose databases before applying it to the development database. The original direct rerun of 001 failed safely on the existing schema. Repeat setup now uses the version recognition described below. |
| Persistence | The development volume is `retailinsight-pb07_warehouse`. All 739 dates and both unknown records survived verification container recreation on a separate named volume. |
| Local credentials | Supplied via the ignored `infra/postgres/.env`. PostgreSQL has no published host port. |

## Schema and dimensions

| Schema | Tables and views observed |
| --- | --- |
| `retail_control` | `source_snapshot`, `replay_checkpoint`, `etl_batch`, `etl_attempt` |
| `retail_stage` | `accepted_line` |
| `retail_dw` | `dim_date`, `dim_product`, `dim_customer`, `dim_country`, `fact_sales`; views `v_dim_date`, `v_active_sales`, `v_daily_sales` |

Catalog inspection verified 10 primary keys, 13 foreign keys, 10 unique
constraints and 38 check constraints, all validated. PostgreSQL reported 26
valid indexes: 20 supporting primary or unique constraints, plus
`one_active_source_snapshot`, `etl_attempt_batch_ix`, `fact_sales_batch_ix`,
`fact_sales_snapshot_date_ix`, `fact_sales_snapshot_product_date_ix` and
`fact_sales_snapshot_country_date_ix`.

Each unknown dimension has exactly one key-0 record with a null business
identifier. The seed inserted 739 dates from 2009-12-01 through 2011-12-09
inclusive. Seeding the same interval again inserted zero rows. Development
staging, fact, batch and checkpoint tables have zero rows.

## Integration checks

- The fixture exercised valid staging, foreign key violations, duplicate
  physical source identity and row IDs, single active snapshot, control
  state and count checks, and invalid staging value checks.
- Catalog precision matched `numeric(18,4)` for unit price, `numeric(28,4)`
  for generated staging and fact amounts, and `numeric(38,4)` for attempt
  totals. An explicit write to the generated staging column was rejected.
- The view fixture verified calendar attributes, known and unknown dimension
  joins, visibility for active snapshots and committed batches, and daily
  gross GBP 30.3702, cancellation GBP 10.1234 and net GBP 20.2468.
- The PB06 compatibility check reused the accepted December 1 Parquet attempt
  `233c3da9-90df-4e1a-8825-620a0f132132`. It verified the clean file checksum
  and mapped all writable staging columns. PostgreSQL generated the exact
  Parquet amount for each of six sampled sale rows by stable row ID
  (GBP 214.4500 combined). The insert omitted the generated amount column.
  Both fixture transactions rolled back.

The first suite run exposed two catalog test query issues: an ambiguous
concatenation on PostgreSQL's internal `char` type and a decimal query that
included a view. Both were corrected in the tests. See the
[setup and verification commands](../../../infra/postgres/README.md).

The final suite passed all six tests in 7.437 seconds on
`retailinsight-pb07-review-test`, starting with an empty database.

## DQ11 correction and retest

The Product Owner accepted the infrastructure evidence and requested a DQ11
correction before final PB07 acceptance. The approved 001 daily and line-level
views did not gate merchandise metrics on DQ11. Migration 002 adds
`v_active_transactions` with review status, and updates `v_active_sales` and
`v_daily_sales` to exclude unresolved and unknown lines from merchandise
metrics. It preserves the existing view output columns and the approved
table schema. The calendar view is unchanged. The
[DQ11 decision](../../decisions/pb07-dq11-merchandise-metrics.md) records the
PB08 reason and rule-version propagation contract and change control.

| Verification | Observed after correction |
| --- | --- |
| Clean installation | `retailinsight-pb07-dq11-clean` applied 001 then 002, with four warehouse views and the same tables, constraints and indexes. |
| Upgrade and repeat | The existing development database recognized 001 and applied 002. A repeat recognized both versions. All 739 dates survived, with zero staging, fact and checkpoint rows after fixture rollback. |
| Signed reconciliation | All 7 fixture lines and their source lineage, IDs and reason values matched between staging and facts. Both signed totals were GBP 44.7468. The transaction review view retained 2 unresolved and 2 unknown lines. |
| Merchandise KPIs | Gross GBP 30.3702, cancellation amount GBP 10.1234 and net GBP 20.2468. There was 1 order, 1 identified customer, 1 cancellation invoice, 3 product units and 2 eligible invoices in the cancellation share denominator. A date with entirely unknown status produced a zero KPI row. |
| Integration | All 6 tests passed in 7.473 s against PostgreSQL 18.7 ARM64. The suite retained the six-row PB06 staging check and verified persistence after container recreation. The DQ11 fixture also passed on the upgraded development database. |

## Formal acceptance

The Product Owner formally accepted PB07 for 5 story points, including the
verified DQ11 correction in migration 002. Accepted progress is 13 of 29
Sprint 2 points and 38 of 93 core project points. Transactional publication,
checkpoint advancement, Airflow and full-volume performance remain pending.
