# Sprint 3 implementation readiness

This checklist follows the approved backlog in DOC-07 V1.1 (section 04).
Sprint 3 has five PBIs totaling **26 core story points**. PB10–PB14 are accepted
for all 26 points. Overall core project acceptance is **80/93 SP**. See the
[Sprint 4 readiness checklist](../sprint-04/readiness.md) for the final 13
core points. Sprint 3 implementation acceptance is complete; administrative
closure remains pending actual ceremonies and records.

| PBI | Approved scope | Points | Readiness focus |
| --- | --- | ---: | --- |
| PB10 | Analytical SQL grouping, summaries and filter-query contracts (F14–F15) | 5 | Define independently checkable fixtures and KPI grain; verify distinct counts at requested scope. |
| PB11 | FastAPI overview route and Vue/D3 overview cards for sales, orders and customers (F16–F18) | 5 | Backend and responsive dashboard use actual committed warehouse values; tests, production build, date filters, states and screenshots verified. |
| PB12 | Trend, product-ranking and country analytics endpoints and views (F19–F21) | 8 | Parameterized SQL, labels and ranking rules verified against the bounded warehouse evidence. Desktop and all 12 mobile checks passed, including the drawer correction. [PB12 evidence](pb12-execution.md) |
| PB13 | Cancellation analytics (F22) | 3 | Accepted; invoice count, signed amount, magnitude and distinct invoice share verified against PostgreSQL and TC22. [Execution evidence](pb13-execution.md) |
| PB14 | Shared date/product filters and consistent loading, empty and error behavior (F23) | 5 | Accepted; all five pages, filter/reset behavior, chart consistency, direct fact sums and all 15 mobile checks verified. [Execution evidence](pb14-execution.md) |

## Reusable verified foundation

- Reuse the accepted PostgreSQL warehouse, migrations, dimensions, DQ11 views
  and published December 1–2 development facts. Do not reset or rebuild its
  volume. Confirm the intended local database and checkpoint before querying.
- Start analytical work with the existing warehouse views and independently
  calculated small fixtures; use committed warehouse facts for the working
  dashboard path. Keep generated query results and credentials out of Git.
- Preserve DQ11 review visibility and merchandise KPI eligibility from
  migration 002. Keep customer identifiers out of analytics responses.
- Build the simplest coherent overview first, then trend/product/country and
  cancellation endpoints, and connect the Vue/D3 dashboard to actual API
  responses. Fixture-only UI states support development but do not satisfy
  DOC-07's final real-data acceptance evidence.

## Entry and acceptance checks

- Review DOC-04, DOC-05, DOC-06, DOC-07 and DOC-09 contracts before splitting
  tasks; assign owners and reviewers during actual sprint planning.
- Verify warehouse health and read-only query access; record source window,
  freshness, KPI definitions and exact filter semantics.
- Add fixture SQL/API checks that independently recompute counts and monetary
  values. Verify response schemas and that shared filters affect every
  applicable KPI/chart consistently.
- Do not change approved scope automatically. Route material metric or scope
  changes through change control.
- Sprint 3 capacity, dates, meeting attendance and task ownership are not
  asserted here; confirm them with the team at planning.
