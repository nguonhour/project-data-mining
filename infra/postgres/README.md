# PB07 PostgreSQL setup

Run the commands from the repository root with Docker Desktop running. The
Compose service uses the official `postgres:18.7-bookworm` image and selects the
native architecture. PostgreSQL 18 follows the Sprint 1 runtime baseline. The
service listens on its Compose network and inside its container. There is no
host port to conflict with other local databases. Use the wrapper for
authenticated TCP connections from inside the container.

[PostgreSQL release support](https://www.postgresql.org/support/versioning/) ·
[Official image tags and architectures](https://github.com/docker-library/official-images/blob/master/library/postgres)

## Initialize development

Create `infra/postgres/.env` with the following variables. Supply a new local
password and restrict the file to your user with `chmod 600 infra/postgres/.env`.
Git ignores this file. Keep the same values when restarting an initialized volume.

```dotenv
POSTGRES_DB=retailinsight
POSTGRES_USER=retail_dev
POSTGRES_PASSWORD=
```

```bash
bash infra/postgres/db.sh up
bash infra/postgres/db.sh migrate
bash infra/postgres/db.sh seed-dates 2009-12-01 2011-12-10
bash infra/postgres/db.sh status
bash infra/postgres/db.sh architecture
bash infra/postgres/db.sh sql -c 'SELECT version();'
```

`migrate` checks migration 001 against the DOC-05 companion SQL and runs
with `ON_ERROR_STOP`. A session advisory lock serializes setup. An empty
database receives 001 followed by 002. An existing 001 database is recognized
by its warehouse objects and receives 002. The runner recognizes 002 by a
version marker written in the same transaction as its views. Repeat setup
recognizes both versions and leaves data in place. Incomplete 001 objects or
an unexpected review view cause an error for inspection. The date seed uses an inclusive
start and exclusive end, covers empty dates, and can be repeated. The local
Compose project uses the named volume `retailinsight-pb07_warehouse`.
`bash infra/postgres/db.sh down` stops the project and retains its volume.

## Run integration verification

Choose a new test project suffix each time and point the suite to the verified
December 1 `pb06-v1.2.0` output manifest already stored locally. The suite
requires the existing Python environment with PyArrow. It uses a fresh database,
recreates the service once to check persistence, and rolls back fixtures.

```bash
export PB07_PROJECT=retailinsight-pb07-test-01
export PB07_PB06_MANIFEST=/path/to/accepted/pb06/output_manifest.json
bash infra/postgres/db.sh up
.venv/bin/python -m unittest discover -s tests/integration -p 'test_pb07_warehouse.py' -v
bash infra/postgres/db.sh down
unset PB07_PROJECT PB07_PB06_MANIFEST
```

The PB06 comparison uses the staging columns from the accepted manifest.
PostgreSQL generates `sales_amount` from `quantity × unit_price`. Omit that
field and the artifact-only fields from inserts. See the
[PB07 execution record](../../docs/sprints/sprint-02/pb07-execution.md).

## Merchandise analytics and reconciliation

Use `retail_dw.v_active_sales` for merchandise line queries by date, product
or country, including cancellation share. `retail_dw.v_daily_sales` aggregates
the same eligible lines. A date with only excluded lines still has a row with
zero merchandise totals and counts. `retail_dw.v_dim_date` serves calendar
attributes.

Use `retail_dw.v_active_transactions` for active committed line review and
`accepted_line` and `fact_sales` for full batch reconciliation. The review
view reports clear, unresolved or unknown DQ11 status. Unresolved and unknown
lines remain in those reconciliation sources.

For PB08, copy PB06 `dq_reason` through staging into facts, preserving null
and empty strings distinctly, and carry the verified manifest's
`rule_version` into each fact. The exact `DQ11_PRODUCT_CODE_REVIEW` token
means unresolved. A null reason or an unrecognized rule version means unknown
unless a flag is present. The reviewed `pb06-v1.2.0` contract uses a non-null
reason with no DQ11 token to indicate clear for this screen.
