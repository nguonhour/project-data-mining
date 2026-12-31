# PB11–PB12 local analytics application

PB11 implements the read-only overview API and Vue/D3 dashboard from DOC-03,
DOC-06 and DOC-07 F16–F18. PB12 adds sales trends, product rankings and
customer-country analytics for F19–F21. The API reuses
`pipeline/analytics/queries.py` and
reads the existing PB08 warehouse over its private Docker network. Nginx
serves the frontend and proxies the API at loopback `127.0.0.1:8088`.
PostgreSQL remains unexposed to the host.

## Start

Prerequisites: Docker Desktop is running, the existing PB08 PostgreSQL service
is healthy, and its network is `retailinsight-pb08_default`.

Build the browser assets first with Node 24.15.0 and the committed npm lockfile.
These commands use a pinned Node container and put generated `dist/` files in
the checkout; the gateway image copies that output and does not download npm
packages during its build.

```bash
docker run --rm -v "$PWD/web/frontend:/workspace" -w /workspace node:24.15.0-alpine3.22 npm ci
docker run --rm -v "$PWD/web/frontend:/workspace" -w /workspace node:24.15.0-alpine3.22 npm test
docker run --rm -v "$PWD/web/frontend:/workspace" -w /workspace node:24.15.0-alpine3.22 npm run build
python3.12 infra/backend/bootstrap_reader.py
docker compose -f infra/backend/compose.yaml up --build -d
docker compose -f infra/backend/compose.yaml ps
```

The bootstrap script creates `infra/backend/.env` with mode 0600 and a random
API-only password, then creates or reconciles the `retailinsight_api` role in
the existing database. It grants `CONNECT`, schema `USAGE`, and `SELECT` only
on the three analytical views and the three control tables needed for source
and date-processing metadata. It does not alter schemas or fact data. The role
is `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOINHERIT`, and defaults to
read-only transactions. The API pool also requests read-only transactions.
Credentials stay in the ignored local `.env`; never copy values into tracked
files or logs.

The bootstrap utility accepts `PB11_API_ENV_FILE` to target a separate ignored
environment file. PB16 uses this option so the expanded demonstration
credential is isolated from the original development API configuration:

```bash
PB11_POSTGRES_CONTAINER=retailinsight-pb16-demo-db-1 \
PB11_API_ENV_FILE=infra/backend/.env.pb16-demo \
PB11_API_DB_USER=retailinsight_pb16_demo \
python3.12 infra/backend/bootstrap_reader.py
docker compose -f infra/backend/compose.pb16-demo.yaml up --build -d
```

The database container must already be healthy and the configured local
PostgreSQL owner credential must authenticate. The generated demo file is
mode 0600 and ignored. The bootstrap applies the existing read-only role
policy; it does not change the warehouse schema, facts, or checkpoint.

Open the overview dashboard at <http://localhost:8088/> and the interactive
API contract at <http://localhost:8088/docs>. The API base path is `/api/v1`;
liveness is `/api/v1/health/live`, readiness is
`/api/v1/health/ready`, and the overview is
`/api/v1/analytics/overview`. PB12 adds `/api/v1/analytics/sales-trend`,
`/api/v1/analytics/top-products` and `/api/v1/analytics/countries`. Each
requires `start_date` (inclusive) and `end_date` (exclusive). Trend accepts
`granularity=day|month` and `metric=gross_sales_gbp|net_sales_gbp`; products
accepts `measure=units|amount` and bounded `limit`; country results accept a
bounded `limit`. `/openapi.json` is available at the same origin.

To stop only the API and gateway containers:

```bash
docker compose -f infra/backend/compose.yaml down
```

This command does not stop or remove the PostgreSQL service or its volume.

## Tests

The image contains PB11 and PB12 tests. Run them inside the API container so the test
process can reach PostgreSQL over the private Docker network:

```bash
docker compose -f infra/backend/compose.yaml exec -T api \
  python -m unittest discover -s /app/tests -v
```

The suite covers actual API-to-warehouse values, invalid parameters and date
boundaries, no-result status, filter parameterization, exact decimal strings,
unknown customer disclosure, trend/product/country aggregations,
response/OpenAPI schemas, a failed database
connection, and read-only role permissions. Integration tests require the
existing active PB08 development warehouse; they do not create another
database or write warehouse records.

## `GET /api/v1/analytics/overview`

Query parameters:

| Parameter | Rules |
| --- | --- |
| `start_date` | Optional ISO date, inclusive. Supply with `end_date`. |
| `end_date` | Optional ISO date, exclusive. Must be later than `start_date`. |
| `stock_code` | Optional exact product code; repeat to select several. |
| `country` | Optional exact customer-country label; repeat to select several. |

With no date range, the route summarizes all active committed facts. With a
date range, it also returns one `date_processing` item per date from the
control tables. `processed_empty` means a committed batch had zero source
input; `not_processed` means no committed batch exists; `processed_no_accepted`
means input existed but no accepted rows were published. A no-result KPI scope
is a successful 200 response with zero totals; date status still shows whether
the date was processed.

The response carries source bounds, latest committed event/window metadata,
canonical filters, transaction/order/customer metrics, DQ11 disclosure counts
and optional date-processing rows. Monetary fields are JSON strings with four
decimal places in GBP, for example `"115936.6200"`. The API reports the count
of sale lines with the unknown customer dimension separately; it never
returns customer IDs or keys. DQ11 unresolved/unknown lines are disclosed and
excluded from merchandise metrics.

Errors use `{"error":{"code":"...","message":"..."}}`; validation
failures return 422, database/source unavailability returns 503, and no
matching data returns 200 with zero totals. Responses contain no SQL text,
credentials, or exception details.

## Frontend verification

The Vite app uses the same-origin API path. Run the frontend unit suite and
typechecked production build with the Node container commands above. For an
actual local browser check on macOS with Google Chrome installed, run from
`web/frontend/` after the containers are healthy:

```bash
npm run verify:browser
```

This checks live warehouse metrics, date boundaries, error and unprocessed
states, responsive width and browser console, then writes desktop/mobile
screenshots under `docs/sprints/sprint-03/evidence/`.
