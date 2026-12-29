# Document register

Team 15 owns each planning document. The Product Owner accepted the V1.1 set, which is also approved by the lecturer and team. V1.2 records confirmed management decisions in DOC-01, DOC-07 and DOC-10. The Product Owner accepted the three revised editions. See the [approval and acceptance register](approval-register.md).

| Document | V1.0 predecessor | Accepted baseline | Latest management revision | Traceability |
| --- | --- | --- | --- | --- |
| [DOC-01 Project charter](../plan/RetailInsight_DOC-01_Project_Charter_V1.1.pdf) | V1.0 | V1.1 | [V1.2 accepted](../plan/RetailInsight_DOC-01_Project_Charter_V1.2.pdf); [V1.3 for review](../plan/RetailInsight_DOC-01_Project_Charter_V1.3.pdf) | DOC-02, DOC-03, DOC-07 and PB01 |
| [DOC-02 Dataset analysis](../plan/RetailInsight_DOC-02_Dataset_Analysis_V1.1.pdf) | V1.0 | V1.1 | V1.1 current | DOC-03, DOC-04, DOC-09 and PB03–PB04 |
| [DOC-03 Requirements and feature catalogue](../plan/RetailInsight_DOC-03_Requirements_Feature_Catalogue_V1.1.pdf) | V1.0 | V1.1 | V1.1 current | DOC-01 scope, DOC-04–DOC-08 implementation plans and DOC-09 acceptance cases |
| [DOC-04 Data pipeline design](../plan/RetailInsight_DOC-04_Data_Pipeline_Design_V1.1.pdf) | V1.0 | V1.1 | V1.1 current | DOC-02 source contract, DOC-03 ETL requirements, DOC-05 publication and DOC-09 quality gates |
| [DOC-05 Data warehouse design](../plan/RetailInsight_DOC-05_Data_Warehouse_Design_V1.1.pdf) | V1.0 | V1.1 | V1.1 current | DOC-04 publication, DOC-06 analytical reads and DOC-09 reconciliation |
| [DOC-06 System architecture](../plan/RetailInsight_DOC-06_System_Architecture_V1.1.pdf) | V1.0 | V1.1 | V1.1 current | DOC-03 requirements, DOC-04 pipeline, DOC-05 warehouse and DOC-09 integration checks |
| [DOC-07 Project management plan](../plan/RetailInsight_DOC-07_Project_Management_Plan_V1.1.pdf) | V1.0 | V1.1 | [V1.2 accepted](../plan/RetailInsight_DOC-07_Project_Management_Plan_V1.2.pdf); [V1.3 for review](../plan/RetailInsight_DOC-07_Project_Management_Plan_V1.3.pdf) | DOC-01 scope, DOC-03 features, DOC-08 optional work and Sprint 1 backlog |
| [DOC-08 ML experiment plan](../plan/RetailInsight_DOC-08_ML_Experiment_Plan_V1.1.pdf) | V1.0 | V1.1 | V1.1 current | DOC-03 F24–F28, DOC-05 committed data, DOC-07 PB17–PB19 and DOC-09 checks |
| [DOC-09 Testing and data quality plan](../plan/RetailInsight_DOC-09_Testing_Data_Quality_Plan_V1.1.pdf) | V1.0 | V1.1 | V1.1 current | DOC-02 and DOC-04 data rules, DOC-03 acceptance, DOC-05 reconciliation and DOC-10 reporting |
| [DOC-10 Final report and presentation framework](../plan/RetailInsight_DOC-10_Final_Report_Presentation_V1.1.pdf) | V1.0 | V1.1 | [V1.2 accepted](../plan/RetailInsight_DOC-10_Final_Report_Presentation_V1.2.pdf); [V1.3 for review](../plan/RetailInsight_DOC-10_Final_Report_Presentation_V1.3.pdf) | DOC-01–DOC-09 and sprint execution evidence |

The original V1.0 PDFs are preserved byte for byte in Git at `67078d7` under `docs/plan/`. To retrieve an original, use `git show 67078d7:docs/plan/<original-filename>`.

The [DOC-05 companion SQL](../plan/RetailInsight_DOC-05_PostgreSQL_Schema_V1.0.sql) retains its V1.0 filename and contents. It is byte-identical to the [warehouse migration](../../warehouse/migrations/001_initial_schema.sql).

V1.3 records the approved internal calendar, the revised PB01 criterion and Sprint 1 acceptance. The V1.1 and V1.2 approved editions remain available.

The [PB07 DQ11 decision](../decisions/pb07-dq11-merchandise-metrics.md) traces
[warehouse migration 002](../../warehouse/migrations/002_dq11_merchandise_metrics.sql)
to DOC-04 and DOC-05. The Product Owner accepted the separate corrective
migration as part of PB07.
