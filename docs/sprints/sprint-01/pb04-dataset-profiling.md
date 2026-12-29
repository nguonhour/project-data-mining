# PB04 — Dataset profiling and data quality analysis

**Status:** Accepted by the Product Owner, as confirmed in the V1.2 finalization request

**Verification date:** 2026-12-29  
**Branch:** `feature/pb04-profiling`  
**Python:** `.venv`, Python 3.12.12; PyArrow 27.0.0

## Source and preservation

PB04 reused the PB03 workbook and its `source_manifest.json`; it did not download the dataset again. Before conversion, the workbook SHA-256 was checked against both manifest `sha256` and `snapshot_id`:

`bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`

The converter read the workbook once in openpyxl read-only mode and streamed rows in batches of 8,192. It wrote typed canonical columns and `source_values_json`, which preserves every original cell value for each non-empty source row, including missing and unparseable values. There was no filtering, cleaning, deduplication, quarantine, or warehouse load.

## Verified source-column mapping

The machine-readable mapping is [`config/source_column_mapping.json`](../../../config/source_column_mapping.json). The verified header mapping is:

| Workbook header | Canonical field | Parquet type | Missing source values |
|---|---|---|---:|
| `Invoice` | `invoice_no` | string | 0 |
| `StockCode` | `stock_code` | string | 0 |
| `Description` | `description` | string | 4,382 (0.410541%) |
| `Quantity` | `quantity` | int64 | 0 |
| `InvoiceDate` | `invoice_date` | timestamp[ms] | 0 |
| `Price` | `unit_price` | decimal128(18, 4) | 0 |
| `Customer ID` | `customer_id` | string | 243,007 (22.766873%) |
| `Country` | `country` | string | 0 |

The required identifiers remain nullable in staged Parquet so source records are preserved. Their required-field policy applies later when deciding whether a row can enter the accepted warehouse fact set.

## Conversion outputs

- Staged snapshot: `data/staged/bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980/`
- Conversion manifest: `conversion_manifest.json` in that directory
- `part-01.parquet`: worksheet `Year 2009-2010`, 525,461 rows, 34,539,852 bytes; SHA-256 `cfc204062876691e426533345f49802f208d1bb8c4615c0403881a82575791e2`
- `part-02.parquet`: worksheet `Year 2010-2011`, 541,910 rows, 35,506,973 bytes; SHA-256 `4d68fbba8228fdc83444ec8b7acc55a65f1bcdf2849e6080baaa762b836a65fe`
- Total: **1,067,371 rows**, **70,046,825 staged bytes**, 13 columns in each Parquet file.

Every row carries `snapshot_id`, `source_sheet`, one-based physical `source_row_number`, and a deterministic `row_id`. The row ID is SHA-256 of the UTF-8 JSON encoding of `[snapshot_id, source_sheet, physical_source_row_number]`. The original cell values are also serialized in `source_values_json`.

## Actual profile

Machine-readable results are in `data/profiles/<snapshot_id>/profile.json`; DQ findings are in `data/profiles/<snapshot_id>/data_quality_report.json`. These generated outputs are excluded from Git.

- **Records:** 1,067,371
- **Fields:** 13; types are `row_id:string`, `snapshot_id:string`, `source_sheet:string`, `source_row_number:int64`, `invoice_no:string`, `stock_code:string`, `description:string`, `quantity:int64`, `invoice_date:timestamp[ms]`, `unit_price:decimal128(18,4)`, `customer_id:string`, `country:string`, `source_values_json:string`.
- **Distinct invoices:** 53,628
- **Distinct products:** 5,304
- **Known customers:** 5,942
- **Countries:** 43
- **Invoice timestamp range:** 2009-12-01 07:45:00 through 2011-12-09 12:50:00
- **Missing values:** 243,007 customer IDs (22.766873%), 4,382 descriptions (0.410541%); no missing invoice, stock code, quantity, invoice date, unit price, or country cells. Metadata columns also have zero missing values.
- **Invalid non-missing values:** 0 quantity values, 0 unit prices, and 0 timestamps failed canonical parsing.

### Numeric distributions

Quantiles use the valid source values and linear interpolation; top values are in the machine-readable profile.

| Measure | Min | p01 | p05 | Median | p95 | p99 | Max | Mean | Zero rows | Negative rows |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Quantity | -80,995 | -3 | 1 | 3 | 30 | 100 | 80,995 | 9.938898 | 0 | 22,950 |
| Unit price (GBP) | -53,594.3600 | 0.2100 | 0.4200 | 2.1000 | 9.9500 | 18.0000 | 38,970.0000 | 4.649388 | 6,202 | 5 |

The extreme quantity and price values warrant review; the profile does not assume they are erroneous or remove them.

### Cancellation, duplicate, and product-code findings

- 19,494 lines have a case-insensitive `C` invoice prefix, across 8,292 distinct cancellation invoice IDs.
- One C-prefixed line has a non-negative quantity; no cancellation line has a non-positive unit price.
- 3,457 rows have a negative quantity without a C prefix. Five rows have a negative unit price.
- Exact groups over the eight canonical business fields (not source position) produced **32,907 potential duplicate groups**, **67,242 rows in those groups**, and **34,335 excess duplicate candidates**. These are candidates only; none were removed.
- A simple review flag (whitespace or non-alphanumeric character in stock code) matched 202 rows and 10 distinct codes. Examples include `BANK CHARGES` and `gift_0001_10` through `gift_0001_90`. These were not classified as products, fees, or invalid codes.

## DQ01–DQ12 evaluation

| Rule | Actual result | Status / disposition |
|---|---|---|
| DQ01 required invoice/stock code | 0 rows missing either field | No issue observed |
| DQ02 timestamp | 0 missing; 0 invalid | No issue observed |
| DQ03 quantity/unit price | 0 missing; 0 invalid | No issue observed |
| DQ04 customer ID | 243,007 missing | Review; preserve source and map to unknown only at warehouse loading |
| DQ05 description/country | 4,382 missing descriptions; 0 missing countries | Review; preserve nulls and use display fallback only where approved |
| DQ06 cancellations | 1 non-negative cancellation quantity; 0 non-positive cancellation prices | Review the one sign exception; keep cancellation lines separate |
| DQ07 signs | 3,457 negative non-C quantities and 5 negative prices | Review/classify as adjustment or exception only under approved rules |
| DQ08 zero measures | 0 zero quantities; 6,202 zero prices | Keep distinct; exclude from positive merchandise revenue pending documented policy |
| DQ09 duplicate candidates | 32,907 groups; 67,242 rows involved; 34,335 excess | Preserve all; review business meaning; rely on row identity to prevent replay duplicates |
| DQ10 stable row IDs | 0 repeated IDs | No issue observed |
| DQ11 product code review | 202 rows/10 codes match the candidate pattern | Manual review; do not infer category or disposition from code format |
| DQ12 source reconciliation | 1,067,371 source rows = 1,067,371 Parquet rows; 1,067,371 distinct row IDs | Pass |

## Proposed transformation decisions

1. Keep the raw workbook immutable and retain all source cell values in staged lineage.
2. Preserve customer ID and description nulls. If accepted rows later load, use the DOC-05 unknown-customer member; do not fabricate identifiers or descriptions.
3. Keep C-prefixed cancellations separate. Require signed quantity and price consistency for the cancellation class; send the single non-negative quantity case for explicit review instead of deleting it.
4. Do not treat negative quantities without a C prefix or negative prices as normal sales. Profiled counts are review candidates for adjustment/exception rules.
5. Keep zero-price records separate from positive merchandise revenue. Do not silently remove or classify them.
6. Do not deduplicate the 34,335 excess candidates. Compare full row identity and business context before proposing any duplicate disposition.
7. Treat unusual stock-code strings only as review flags; use a reviewed mapping if non-merchandise classes are later needed.

These proposals need approval against actual project requirements before implementation. PB04 did not implement a cleaning policy or warehouse load.

## Verification and runtime

- Workbook checksum verified against the PB03 source manifest before conversion.
- Conversion manifest reconciles per-sheet and total row counts; the Parquet files have recorded SHA-256 checksums.
- Re-running the converter returned `created: false` after checksum/manifest/footer verification; it did not parse Excel or recreate the files.
- The final Parquet profiling pass took **15.382 seconds** on this host. The report records that runtime. The conversion v1.0 manifest does not record conversion wall time; no second Excel scan was performed solely to time it.
- `.venv/bin/python -m unittest discover -s tests/unit -p 'test_pb04_source.py' -v` — 2 fixture tests passed.
- `py_compile` succeeded for the source scripts; `pip check` is recorded in PB02 and PyArrow 27.0.0 was installed and pinned for PB04.
- Staged Parquet and machine-readable profile outputs remain excluded from Git.

## Limitations and next step

The duplicate definition is exact equality across eight canonical business fields; it is not proof that a transaction is erroneous. Code-format review is deliberately broad. No ETL acceptance/quarantine disposition, fact loading, or warehouse migration was performed. PB05 can now define deterministic historical batch/window selection and replay tracking using the verified snapshot and stable source row IDs.
