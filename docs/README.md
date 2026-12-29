# RetailInsight documentation

## Planning documents

The ten original PDFs and the DOC-05 companion SQL are preserved in `docs/plan/`. The documents are proposed designs and plans; their presence does not establish implementation, approval, execution, or test results.

| ID | Document | Focus |
| --- | --- | --- |
| DOC-01 | `RetailInsight_DOC-01_Project_Charter_V1.0.pdf` | Project purpose, scope, stakeholders, and constraints |
| DOC-02 | `RetailInsight_DOC-02_Dataset_Analysis_V1.0.pdf` | Dataset context and profiling plan; measured results are recorded in `sprints/sprint-01/pb04-dataset-profiling.md` |
| DOC-03 | `RetailInsight_DOC-03_Requirements_Feature_Catalogue_V1.0.pdf` | Functional and non-functional requirements |
| DOC-04 | `RetailInsight_DOC-04_Data_Pipeline_Design_V1.0.pdf` | Acquisition, staging, Airflow/PySpark batch flow, attempt artifacts, quality and recovery |
| DOC-05 | `RetailInsight_DOC-05_Data_Warehouse_Design_V1.0.pdf` | PostgreSQL star schema, control tables, loading and analytics |
| DOC-05 SQL | `RetailInsight_DOC-05_PostgreSQL_Schema_V1.0.sql` | Original proposed PostgreSQL schema |
| DOC-06 | `RetailInsight_DOC-06_System_Architecture_V1.0.pdf` | Component boundaries and local deployment design |
| DOC-07 | `RetailInsight_DOC-07_Project_Management_Plan_V1.0.pdf` | Provisional backlog, sprint plan, roles, and evidence gates |
| DOC-08 | `RetailInsight_DOC-08_ML_Experiment_Plan_V1.0.pdf` | Optional forecasting experiment protocol |
| DOC-09 | `RetailInsight_DOC-09_Testing_Data_Quality_Plan_V1.0.pdf` | Planned test cases and quality rules |
| DOC-10 | `RetailInsight_DOC-10_Final_Report_Presentation_V1.0.pdf` | Final-report and presentation framework; results pending |

DOC-04 through DOC-07 are the primary implementation references. Resolve conflicts in favor of the documented batch pipeline, PostgreSQL warehouse, layered web application, and provisional evidence-based sprint plan. Do not infer measured behavior from proposed designs.

## Working records

- `sprints/sprint-01/` — planning, backlog, daily log, review, and retrospective templates. Sprint records distinguish planned, accepted, and review-ready work with evidence links.
- `decisions/` — architecture and scope decisions (none recorded yet).
- `evidence/` — links or copies of run and test artifacts when needed; PB02–PB04 evidence is recorded under `sprints/sprint-01/`.

## Artifact contract

Keep original datasets immutable under `data/raw/`; standardized historical partitions belong under `data/staged/`. Canonical pipeline outputs are scoped to a batch and attempt under `data/attempts/<batch_id>/<attempt_id>/` (accepted records, quarantine records, quality report, and output manifest). Profiling results belong under `data/profiles/`. Generated datasets and local secrets are excluded from Git.
