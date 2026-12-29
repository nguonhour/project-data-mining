# Sprint 1 daily logs

Add one dated entry per working day. Record observed work and evidence, not planned outcomes.

## YYYY-MM-DD

- Completed work (with file/commit/evidence links):
- In progress:
- Blockers/decisions needed:
- Next step:

## 2026-12-29

- Verified Git branch `main` and clean starting state at `a387c5e`.
- Created `.venv` with Python 3.12.12; installed and imported pandas 2.3.3 and openpyxl 3.1.5; `pip check` reported no broken requirements.
- Captured exact Python dependency versions in `requirements.txt` and recorded the selected interpreter in `.python-version`.
- Verified ignore rules for the virtual environment, `.env`, generated data areas, dependency/build outputs.
- Verified Docker Desktop daemon architecture `aarch64` and ran an ARM64 Alpine container successfully.
- Evidence: [PB02 environment verification](pb02-environment-verification.md).
- Blockers: none for PB02 local development foundation. Full application/service installation remains out of PB02 scope.

- Acquired the official UCI Online Retail II workbook and registered SHA-256 snapshot `bcbe73b35f5b7babf197fb0cb983a11f5d9ff929078d4aa53d171b1f2df2e980`; measured 45,622,278 bytes.
- Inspected both workbook sheets: 525,461 and 541,910 data rows (1,067,371 total), with actual source headers recorded in `source_manifest.json`; independent inspection matched the manifest.
- Repeated registration with the stored workbook returned `created: false`; file hash, size, mtime, and inode did not change. Raw workbook and manifest are gitignored.
- Evidence: [PB03 dataset acquisition](pb03-dataset-acquisition.md). PB03 is ready for Product Owner review; profiling and duplicate analysis remain pending for PB04.

- Reused the PB03 snapshot and installed/pinned PyArrow 27.0.0. Converted both sheets once into snapshot-scoped Parquet, preserving all 1,067,371 source rows, raw source values, worksheet/source row lineage, and deterministic row IDs.
- Profiled only Parquet: 13 columns, 243,007 missing customer IDs, 4,382 missing descriptions, 32,907 potential exact business-field duplicate groups, 19,494 C-prefixed lines, and no parse-invalid quantity/price/timestamp values. DQ12 source/Parquet count and row-ID uniqueness passed.
- Repeated conversion returned `created: false`; the verified Parquet artifacts were reused. Two PB04 fixture tests passed.
- Evidence: [PB04 dataset profiling](pb04-dataset-profiling.md). PB04 is ready for Product Owner review; no rows were cleaned or removed.

### Baseline revision

- Recorded the owner-confirmed planning approval and Team 15 membership and publication consent.
- Reviewed PB01 against DOC-07. Deadline, sprint capacity and individual responsibilities remain open. See [PB01 review](pb01-baseline-review.md).
- PB02 and PB03 remain accepted. PB04 awaits Product Owner acceptance. PB05 is pending implementation.

### V1.2 management revision

- Recorded Product Owner acceptance of V1.1 and PB04, confirmed responsibilities and the four-week capacity plan.
- Recorded 18 of 25 accepted Sprint 1 points (72%). PB01 remains open for deadline confirmation. PB05 remains pending.
