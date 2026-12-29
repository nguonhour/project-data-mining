# PB03 — Dataset acquisition and registration

**Status** — Accepted. See the [acceptance report](acceptance-report.md).

**Verification date:** 2026-12-29  
**Branch:** `feature/pb03-dataset-acquisition`  
**Python:** project `.venv`, Python 3.12.12

## Source and license

- Dataset: UCI Online Retail II
- Official dataset page: <https://archive.ics.uci.edu/dataset/502/online+retail+ii>
- Official download archive: <https://archive.ics.uci.edu/static/public/502/online%2Bretail%2Bii.zip>
- DOI: <https://doi.org/10.24432/C5CG6D>
- License on the UCI record: Creative Commons Attribution 4.0 International (CC BY 4.0), <https://creativecommons.org/licenses/by/4.0/>
- Attribution: Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. DOI 10.24432/C5CG6D.

The workbook was obtained from the archive linked by the official UCI dataset page. The archive contained the expected `online_retail_II.xlsx` workbook. The workbook was copied byte-for-byte into the raw snapshot directory; no worksheet or transaction was cleaned or transformed.

## Registered source snapshot

- Snapshot ID (SHA-256): `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`
- Workbook: `data/raw/bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980/online_retail_II.xlsx`
- File size: **45,622,278 bytes**
- SHA-256: **`bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`**
- Acquisition/registration timestamp: `2026-12-29T06:56:37.636391+00:00`
- Manifest: `data/raw/bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980/source_manifest.json`

## Observed workbook structure

Rows below count non-empty worksheet rows after the first non-empty header row. The workbook was scanned in read-only mode; these are source counts, not cleaned or accepted counts.

| Worksheet | Actual headers in source order | Data rows |
|---|---|---:|
| `Year 2009-2010` | `Invoice`, `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `Price`, `Customer ID`, `Country` | 525,461 |
| `Year 2010-2011` | `Invoice`, `StockCode`, `Description`, `Quantity`, `InvoiceDate`, `Price`, `Customer ID`, `Country` | 541,910 |
| **Total** | | **1,067,371** |

The measured combined count matches the UCI record’s published 1,067,371 instances and DOC-02’s reported count. This is a row-count comparison only; null profiling, duplicate-candidate analysis, type validation, and transformation decisions remain PB04 work.

## Reusable source tools

- `pipeline/source/acquire_dataset.py` downloads the official ZIP (or accepts an existing `.xlsx` via `--workbook`), extracts only the expected workbook, computes SHA-256, registers the workbook under that hash, and writes the source manifest. If the snapshot already exists, it verifies its workbook and manifest and returns `created: false`; it refuses conflicting or incomplete snapshot contents.
- `pipeline/source/inspect_workbook.py` reports SHA-256, byte size, actual worksheet names, headers, and non-empty data row counts without modifying the workbook.

Examples from repository root:

```bash
.venv/bin/python pipeline/source/acquire_dataset.py --download
.venv/bin/python pipeline/source/acquire_dataset.py --workbook path/to/online_retail_II.xlsx
.venv/bin/python pipeline/source/inspect_workbook.py data/raw/<snapshot_id>/online_retail_II.xlsx
```

## Verification evidence

1. `.venv/bin/python pipeline/source/acquire_dataset.py --download` completed against the official UCI archive and returned `created: true` with the snapshot and observed workbook metadata above.
2. `shasum -a 256 data/raw/<snapshot_id>/online_retail_II.xlsx` returned the snapshot ID exactly; the manifest’s `sha256` and `snapshot_id` fields match it.
3. `.venv/bin/python pipeline/source/inspect_workbook.py data/raw/<snapshot_id>/online_retail_II.xlsx` independently reproduced the manifest’s checksum, size, sheet names, headers, per-sheet counts, and total count exactly.
4. Re-running `pipeline/source/acquire_dataset.py --workbook data/raw/<snapshot_id>/online_retail_II.xlsx` returned `created: false` and the same snapshot ID. Before/after SHA-256, byte size, modification time, and inode were identical. Only one hash-named snapshot directory exists under `data/raw/`.
5. `git check-ignore --no-index -v` matched both the raw workbook and `source_manifest.json` under `/data/raw/*`. The local dataset and generated manifest remain excluded from Git.

The raw workbook is intentionally not committed. PB03 does not execute the warehouse migration or implement the ETL pipeline.
