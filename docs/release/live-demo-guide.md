# RetailInsight live demonstration guide

## Current status and verified warehouse

The PB16 expanded warehouse stack is running at loopback
<http://localhost:8089/>. The PostgreSQL owner credential from the ignored
local `infra/postgres/.env` was used only by the local bootstrap utility to
provision the demo role; the API does not use the owner credential. The
existing development API role was left unchanged. A separate role,
`retailinsight_pb16_demo`, was configured as login-only,
`NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOINHERIT`, `NOREPLICATION`,
`NOBYPASSRLS`, with default read-only transactions. It has SELECT only on the
approved three analytical views and three control tables. Its randomly
rotated credential is stored only in ignored mode-0600
`infra/backend/.env.pb16-demo`.

The gateway readiness endpoint returned HTTP 200. Direct SQL and the live API
both confirmed 179 committed windows, 216,258 processed source lines, 216,257
facts, one quarantined row, GBP 3,917,643.5710 accepted signed fact amount,
latest committed event date May 28, 2010, next checkpoint May 29, 2010, and 560
unprocessed windows. No business data, migrations, or checkpoints were
changed to restore connectivity.

The original application at port 8088 remains on a separate two-day,
6,500-fact development warehouse. Do not describe it as the expanded release.
The browser-control connection was unavailable during PB16, so live page
navigation, interactive filter/reset behavior, and expanded-warehouse browser
screenshots have not been verified. The API results below are actual, not a
claim that the browser walkthrough was completed.

## Start the expanded demo stack

Prerequisites: Docker Desktop, the preserved volume
`retailinsight-pb15-backfill-pilot_warehouse`, ignored owner settings in
`infra/postgres/.env`, and ignored application settings in
`infra/backend/.env.pb16-demo`. The PB16 Compose profile keeps PostgreSQL and
FastAPI internal and publishes only Nginx on loopback port 8089.

```bash
docker compose -f infra/backend/compose.pb16-demo.yaml up --build -d
docker compose -f infra/backend/compose.pb16-demo.yaml ps
curl -fsS http://127.0.0.1:8089/api/v1/health/ready
```

The read-only demo role was provisioned with the existing owner-only bootstrap
utility. If its local env file is lost, provision it again using the owner
credential already held in the ignored PostgreSQL env file; do not put any
credential value in a command, log, screenshot, or Git file:

```bash
PB11_POSTGRES_CONTAINER=retailinsight-pb16-demo-db-1 \
PB11_API_ENV_FILE=infra/backend/.env.pb16-demo \
PB11_API_DB_USER=retailinsight_pb16_demo \
python3.12 infra/backend/bootstrap_reader.py
docker compose -f infra/backend/compose.pb16-demo.yaml up -d --force-recreate api gateway
```

## Live API and SQL reconciliation

Use the half-open historical interval `[2009-12-01, 2010-05-29)` for the
accepted release window. Actual checks returned HTTP 200 for Overview, Sales
Trend, Top Products, Countries and Cancellations.

| Result | Direct SQL | Live API |
| --- | ---: | ---: |
| Committed windows | 179 | `source.committed_window_count`: 179 |
| Processed source rows | 216,258 | Batch/control state |
| Accepted facts | 216,257 | `metrics.eligible_transaction_lines`: 216,196 DQ11-clear lines; not total facts |
| Quarantine rows | 1 | Batch/control state |
| Accepted signed amount | GBP 3,917,643.5710 | Control/fact reconciliation; not a merchandise KPI |
| Latest committed date / next checkpoint | May 28 / May 29, 2010 | `source.latest_committed_event_date`: May 28, 2010 |
| Remaining source windows | 560 | Full source-calendar coverage: 560 `not_processed` |
| DQ11 clear / unresolved / unknown | 216,196 / 61 / 0 | Overview: 61 review, 0 unknown |
| Merchandise gross / cancellations / net | GBP 4,195,183.5210 / 219,109.9400 / 3,976,073.5810 | Same API metric totals; GBP strings retain four decimals |
| Cancellation invoices / eligible invoice denominator / share | 2,037 / 10,628 / 19.1664% | Same Cancellations result |

For product code `85123A` over the full committed range, direct SQL and API
returned GBP 76,127.9100 gross sales, GBP 433.7000 cancellation magnitude,
and GBP 75,694.2100 net. The 179-point gross and net daily trend sums exactly
match the corresponding Overview totals. The Countries net amounts sum to
GBP 75,694.2100. For `[2009-12-01, 2009-12-03)`, the same product has 36 sale
lines, 1,011 sale units and GBP 2,656.4100 gross sales; the cancellation
signed amount is −GBP 2.9500 and net sales are GBP 2,653.4600.

DQ11 unresolved rows remain in fact reconciliation but are excluded from the
merchandise views. Of the 216,257 facts, 216,196 are clear, 61 unresolved, and
none have unknown review status. Accepted signed amount covers every accepted
fact and must not be presented as merchandise revenue.

## Manual browser walkthrough and screenshots

Open <http://localhost:8089/> in Chrome. This is the remaining manual
verification because the automated browser connection was unavailable in this
run. After the dashboard finishes loading, verify the five pages:

1. Overview
2. Sales analytics
3. Product analytics
4. Country analytics
5. Cancellation analytics

Apply date range December 1, 2009 through May 29, 2010 (end exclusive) and
product `85123A`. Confirm Overview shows GBP 76,127.91 gross and GBP 75,694.21
net; the 179 daily gross/net points sum to those same totals. Confirm product
rankings show only `85123A` and country net amounts sum to GBP 75,694.21.
Reset the product filter and confirm the unfiltered totals return to GBP
4,195,183.5210 gross and GBP 3,976,073.5810 net. Select December 1 through
December 3 with the product filter and confirm the measured lines, units and
amounts listed above. Confirm coverage distinguishes 142 processed dates, 37
processed-empty dates, and 560 not-processed dates over the full 739-day
source calendar.

Save actual screenshots only after each page and filter response settles, with
these suggested paths under `docs/sprints/sprint-04/evidence/`:

- `pb16-expanded-overview-desktop.png`
- `pb16-expanded-sales-desktop.png`
- `pb16-expanded-product-85123A.png`
- `pb16-expanded-countries-85123A.png`
- `pb16-expanded-cancellations-85123A.png`
- `pb16-expanded-overview-filter-reset.png`

Do not label old PB11–PB14 screenshots from the 6,500-fact development
warehouse as screenshots from the expanded volume.

## Four-minute-fifteen-second demo sequence

| Time | Proposed presenter | Action |
| --- | --- | --- |
| 0:30 | Chantha Mengkorng | Show the registered UCI source, DOI/license, snapshot and source-row total. |
| 1:10 | Hong Dyhengmesa | Show the DAG and saved accelerated scheduler-triggered evidence; label it as saved evidence. |
| 0:45 | Hong Dyhengmesa | Show the read-only warehouse, 179 committed windows and checkpoint. |
| 1:00 | Hak Sengkea | Show the expanded UI after the browser walkthrough passes; apply and reset filters. |
| 0:50 | Bun Sengleang | Explain DQ11, the 61 unresolved records and DQ12 reconciliation without running a batch. |

This allocation is proposed from the responsibility matrix, not confirmed or
rehearsed. The full ten-slide plan remains 15:00. Do not claim live Airflow
execution unless a new actual run is observed; the PB15 179-window replay was
direct pipeline execution.

## Safe fallback and stop procedure

If Chrome/browser checks remain unavailable, state that the expanded API and
SQL reconciliation passed but the browser walkthrough did not. Use the actual
PB11–PB14 screenshots only as 6,500-fact development UI evidence and the
PB15 report for expanded warehouse facts. The accelerated Airflow run is
previous saved evidence. Do not run more historical batches or alter the
checkpoint for a presentation.

To stop the demo services while preserving the external warehouse volume:

```bash
docker compose -f infra/backend/compose.pb16-demo.yaml stop
```

Do not use `down -v`, delete the volume, reinitialize the database, or change
its checkpoint.
