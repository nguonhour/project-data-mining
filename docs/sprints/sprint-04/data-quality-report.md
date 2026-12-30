# PB15 data quality report

## Snapshot and lineage reconciliation

The raw workbook was hashed without opening/parsing it. Actual SHA-256 equals
the immutable snapshot ID
`bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`; actual
and manifest sizes are 45,622,278 bytes. The source manifest records
1,067,371 rows. The staged partition manifest records 1,067,371 dated rows,
0 invalid-date rows, and the same 1,067,371 total. It contains 604
non-empty date partitions within a 739-window calendar. No workbook scan or
full historical transform was repeated.

The live development warehouse contains two committed batches and 6,500
facts, with 6,500 unique row IDs and signed amount GBP 115,936.6200 for Dec
1–2, 2009. The checkpoint remains Dec 3. This is a bounded source-to-fact
slice, not a claim that the entire 1,067,371 rows have been published.

## DQ01–DQ12 review

| Rule | PB15 observation and linked evidence | Result |
| --- | --- | --- |
| DQ01 Required invoice/product identifiers | Invalid-key fixtures quarantine with explicit reason; actual PB06 batches reconcile. [PB06](../sprint-02/pb06-execution.md) | PASS, fixture/bounded |
| DQ02 Invalid/missing timestamp | Source manifest has 0 invalid-date rows; PB06 invalid/null-date path and fixture preserve exception handling. | PASS, fixture + manifest |
| DQ03 Invalid quantity/price | Parse/required numeric fixtures quarantine without fabricating amounts. | PASS, fixture |
| DQ04 Missing customer | Valid rows retained; active warehouse has 1,888 facts using unknown-customer key 0; identified-customer KPI excludes unknown. | PASS |
| DQ05 Missing description/country | Nullable descriptions and approved unknown-country mapping are covered by PB06/PB07 fixtures. Active 6,500 facts have 0 unknown country keys. | PASS, fixture/bounded |
| DQ06 Cancellation invoice flag | Active warehouse has 130 cancellation lines, signed GBP -1,929.3900. Case-insensitive C-prefix and sign fixtures pass. | PASS |
| DQ07 Non-C negative quantity / negative price | Adjustment rows remain retained and out of merchandise sale KPIs; 10 current adjustment rows. | PASS, fixture/bounded |
| DQ08 Zero quantity/price | 5 current free/zero rows retained, with GBP 0.0000 signed amount. | PASS |
| DQ09 Duplicate business candidates | Candidate rows are flagged and retained. The 50,000-row benchmark retained 1,053 candidates; no candidate rows were removed. | PASS, bounded |
| DQ10 Stable source identity/replay | PB07 unique constraints, PB08 duplicate replay and 6,500 distinct active row IDs verified. | PASS, fixture/bounded |
| DQ11 Unusual/ambiguous product code | All 6,500 current facts report DQ11 `clear`; PB04 found 202 review candidates across 10 codes at snapshot profile, and PB06 preserves review signals without format-based quarantine. | PASS, rule/eligibility evidence |
| DQ12 Input/accepted/quarantine reconciliation | Source partitions total 1,067,371 = 1,067,371 dated + 0 invalid-date. PB06 50k benchmark: 50,000 = 50,000 accepted + 0 quarantined; PB08/PB09 actual batches match their manifests/facts. | PASS, partition + bounded batches |

## Current warehouse summaries

The active 6,500 facts classify as 6,355 sales, 130 cancellations, 10
adjustments and 5 free/zero lines. Sales sum to GBP 117,866.0100;
cancellations sum to GBP -1,929.3900; net eligible sale/cancellation amount
is GBP 115,936.6200. All 6,500 have clear DQ11 status. Decimal precision is
preserved as PostgreSQL numeric and API string values.

No transaction rows were deleted or transformed during PB15. Profile-level
duplicate candidates remain review signals, not a deduplication instruction.
The full historical source-to-fact row-ID equality and full-history monetary
reconciliation are still unverified.

## Subsequent isolated real-data audit

Across 179 contiguous windows, there were 216,258 distinct source IDs.
The exact disjoint union was 216,257 published IDs and one quarantine
(DQ06/DQ07 cancellation sign conflict). Every accepted amount matched source
quantity × price, clean Parquet and facts. Total accepted signed GBP was
3,917,643.5710. Accepted flags included 48,395 missing-customer, 1,301
adjustment, 2,028 free/zero, 4,835 potential-duplicate and 61 DQ11 product-code
review flags. Counts may overlap. No accepted review flag was used to discard
a row. DQ10 and DQ12 are verified for this contiguous scope, with full snapshot
reconciliation still open. [Final verification](final-release-verification.md)

Direct database checks confirmed 61 unresolved DQ11 records in the
reconciliation view (GBP −4,835.6500 signed) and 216,196 clear records
(GBP 3,922,479.2210 signed). The merchandise input view contained exactly
the 216,196 clear records. The quarantine's raw quantity × price was
GBP 373.5700 and is separate from accepted financial totals.
