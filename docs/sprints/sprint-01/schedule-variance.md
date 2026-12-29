# Schedule variance and recovery proposal

Assessment date is **2026-12-29** in the project workspace timezone (UTC+07). The [approved internal calendar](../../baseline/project-calendar.md) remains the reference schedule.

| Event | Plan | Actual evidence |
| --- | --- | --- |
| Sprint 1 delivery | 2026-12-06 to 2026-12-12 | PB02–PB04 verification is dated 2026-12-29. PB03 acquisition and PB04 conversion manifests and the PB05 partition manifest also show execution on 2026-12-29. |
| Sprint 1 implementation acceptance | By planned Sprint 1 end on 2026-12-12 | Final PB01 and PB05 decisions recorded on 2026-12-29, **17 calendar days after planned end**. |
| Sprint Review, Retro and administrative closure | Sprint 1 close | Pending. Dates and participation are unrecorded. |
| Sprint 2 and Sprint 3 | 2026-12-13 to 2026-12-26 | Both planned windows have elapsed. Sprint 2 implementation is outside this closure task. |
| Sprint 4 and internal target | 2026-12-27 to 2027-01-02 | Assessment occurs during planned Sprint 4. Target remains 2027-01-02. |

Four full calendar days follow the assessment date through the internal target. At 25 person-hours per week, a straight-line four-day allowance is approximately **14.3 person-hours** before coordination and review. This is a planning illustration. Individual remaining hours, including any time still available on December 29, must be confirmed. Remaining baseline work is **68 core points** (29 + 26 + 13), plus 13 optional points. Story points are relative estimates and historical velocity is unavailable.

**Recovery proposal for approval.** First confirm actual availability and the lecturer deadline. In parallel, estimate PB06 fixture transformation and PB07 fresh database verification. Prioritize one verified transaction from staged input through accepted/quarantined output, transactional publication and a retry with unchanged checkpoint on failure. Then verify one Airflow run and prepare a reproducible demo with evidence. Reassess feasible remaining dashboard, report and presentation work against the confirmed hours. Prioritize the core release ahead of optional forecasting and large replays. Escalate any shortfall or proposed delivery change through [change control](../../baseline/change-control.md) before treating it as approved.
