# PB15 final release verification

## Isolated historical replay

Ran the accepted PB09 task adapter directly in sequence against
`retailinsight-pb15-backfill-pilot`, an isolated PostgreSQL 18.7 ARM64 Compose
project with a fresh named volume and migrations 001 and 002. Each window used
PB05 identity, PB06 v1.2.0 transformation, and PB08 staging and transactional
publication. The direct launcher issued each next window immediately. No
Airflow scheduler participated in this replay.

| Measure | December pilot | Completed scope including pilot |
| --- | ---: | ---: |
| Historical range, start inclusive and end exclusive | 2009-12-01 to 2010-01-01 | 2009-12-01 to 2010-05-29 |
| Committed windows | 31 | 179 of 739 |
| Populated / empty windows | 21 / 10 | 142 / 37 |
| Source rows and distinct source IDs | 45,228 | 216,258 |
| Accepted facts and distinct fact IDs | 45,228 | 216,257 |
| Quarantined | 0 | 1 |
| Accepted signed amount (GBP) | 799,847.1100 | 3,917,643.5710 |
| Committed batches / attempts | 31 / 31 | 179 / 179 |
| Checkpoint, exhausted | 2010-01-01, false | 2010-05-29, false |

The December pilot took 260.820 seconds across timed windows. Its mean of
8.41 seconds per window projected roughly 99 minutes for the initial 708
remaining windows. The 148-window continuation spanned 5,421.630 seconds
between first and last journal events, including three long elapsed gaps
of about 17, 19 and 34 minutes during the interrupted session. Its median
within-window journal interval was 8.571 seconds. Based on the pilot mean,
560 remaining windows would take about 79 minutes before any interruptions
or workload growth. The continuation was stopped at a committed report
boundary for this review. No active attempt or owner marker remained.

An independent audit compared each window's source Parquet IDs to its
disjoint clean and quarantine outputs, checked exact identity coverage and
cross-window uniqueness, and matched every accepted amount to source
quantity × unit price, clean Parquet, and the warehouse fact. It also matched
per-attempt accepted sums and pinned output manifest digests. The one
quarantine was a DQ06/DQ07 cancellation sign conflict on February 1 (1,399
input = 1,398 accepted + 1 quarantined). It is absent from facts and included
in source reconciliation. Its raw quantity × price was GBP 373.5700,
so raw signed arithmetic totals GBP 3,918,017.1410 including that line.
This raw sum is separate from the accepted financial total. The 179 finished journals each recorded a
successful final report, with no failed warehouse attempts. Historical
exhaustion remains pending. The PB09 fixture exhaustion result remains valid.

The named volume and attempt artifacts are retained. On this host, resume
from the repository root using the saved direct launcher:

```bash
PB07_PROJECT=retailinsight-pb15-backfill-pilot bash infra/postgres/db.sh up
.venv/bin/python data/attempts/pb15-final/resume.py
```

The launcher reads the durable checkpoint and reuses per-day journals.
Artifacts and the local launcher are under ignored `data/attempts/`.
A [repository procedure](resume-isolated-replay.md) can resume the replay
without the local launcher.
If a future interruption leaves an owner marker, use the recovery steps
in the [Airflow operator guide](../../../airflow/README.md) before starting a
different window.

## TN07 fresh checkout on the existing Mac

Extracted a clean Git tree at PB14 merge `392dc12` with `git archive HEAD`.
Created three fresh Python 3.12.12 environments from the committed
requirements files. All three passed `pip check`. Fresh Airflow 3.2.2
metadata migration and connection checks passed, and the DAG import error
list was empty. The existing Temurin 21+35 through `JAVA_HOME` ran the
PySpark 4.0.3 December 1 transform and PB08 loader successfully. The
initial macOS Java finder selected Java 25 and Spark failed with
`Subject.getSubject is not supported`. Use the explicit Java 21 home and
verify `"$JAVA_HOME/bin/java" -version` before starting Spark.

Copied the registered snapshot and staged artifacts to the clean tree and
confirmed the workbook's SHA-256 matched the snapshot ID. This tested
verified artifact availability from the existing host. The checkout did
not download or parse the workbook. Migrations 001 and 002 applied to the
fresh volume for `retailinsight-pb15-clean`. A repeat recognized both
versions. December 1 publication produced 3,223 facts, zero quarantines,
GBP 53,173.0300 signed and a December 2 checkpoint.

The locked Vue build passed with Node 24.15.0 and Vite 8.4.6. The existing
FastAPI and Nginx images built from the clean tree using the local Docker
layer cache. Compose used the fresh warehouse network and a separate
loopback port, 18088, with a fresh read-only API credential. FastAPI
readiness and Nginx returned HTTP 200. Chrome loaded the Vue dashboard,
received HTTP 200 for the live Overview request and rendered 3,223 eligible
lines and £53,173.03 net with zero page errors.
[Chrome screenshot](evidence/pb15-tn07-clean-overview.png)

TN07 covers a clean checkout, fresh Python environments, a fresh volume,
existing verified source artifacts, and local dashboard connectivity on the
existing Apple Silicon Mac. Independent machine setup, fresh source
acquisition and a cold Docker image build were outside this run. At the time of this verification record, Product Owner scope approval was
pending. The later final PB15 acceptance records approval of bounded local
release scope and same-host TN07 evidence; independent host verification
remains unverified.

## Scheduling

The [PB09 scheduler-triggered demo and fixture exhaustion evidence](../sprint-02/pb09-execution.md)
is preserved. The normal midnight UTC schedule remains configured and
unobserved. Record explicit approval if the release relies on demo schedule
evidence and the verified daily configuration in place of a midnight run.

## Final state and review

The proposed TN03 bound remains supported by the original 4.752-second
measurement. The expanded TN04 sample exceeded the proposed target with
5,375.07 ms overall p95. [Performance report](performance-report.md)

The original development warehouse still reports 6,500 distinct facts,
GBP 115,936.6200 signed and a December 3, 2009 checkpoint. The two new PB15
test stacks were stopped after verification and both named volumes were
retained. [Current release gate](release-readiness.md)


## Superseding PB15 acceptance disposition

The Product Owner subsequently approved the bounded 179-window release scope,
confirmed that all five Team 15 members approved TN03/TN04, and formally
accepted PB15 for 8 SP. The accepted result is 88/93 overall core SP and 8/13
Sprint 4 SP; PB16 remains pending at 5 SP. The 560-window deferral and all
other stated limitations remain. See [PB15 acceptance report](acceptance-report.md).
