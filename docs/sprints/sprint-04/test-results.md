# PB15 test results

## Executed suites

| Suite | Command / environment | Result |
| --- | --- | ---: |
| PB04 source fixture | `.venv/bin/python -m unittest discover -s tests/unit -p 'test_pb04_source.py' -v` | 2 passed |
| PB05 replay/partition fixture | `.venv/bin/python -m unittest discover -s tests/unit -p 'test_pb05_replay.py' -v` | 7 passed |
| PB06 transformation fixture | `.venv-pb06/bin/python -m unittest discover -s tests/unit -p 'test_pb06_transform.py' -v` | 10 passed |
| PB10 query contract unit suite | `.venv/bin/python -m unittest discover -s tests/unit -p 'test_pb10_analytics.py' -v` | 6 passed |
| PB07 fresh-database integration | `PB07_PROJECT=retailinsight-pb07-pb15 … unittest … test_pb07_warehouse.py` | 6 passed |
| PB08 publication/recovery integration | `PB07_PROJECT=retailinsight-pb08-test-pb15 … unittest … test_pb08_publication.py` | 2 passed |
| PB09 DAG configuration | `.venv-pb09/bin/python -m unittest discover -s tests/integration -p 'test_pb09_dag.py' -v` | 1 passed |
| PB10 current warehouse integration | `.venv/bin/python -m unittest discover -s tests/integration -p 'test_pb10_analytics.py' -v` | 8 passed after rerunning with Docker access |
| FastAPI regression | `docker compose -f infra/backend/compose.yaml exec -T api python -m unittest discover -s tests -v` | 26 passed |
| Frontend | Node 24.15.0 Docker `npm test` | 19 passed (3 files) |
| Production build | Node 24.15.0 Docker `npm run build` | TypeScript check and Vite build passed |
| Browser/system UI | `node web/frontend/scripts/verify-pb15-browser.mjs` with Chrome access | Passed; 0 normal-operation page/console errors; 15/15 mobile combinations |
| PB08 fixture backup and restore | `pg_dump -Fc` streamed to `pg_restore` into a separate DB in isolated test project | Restored 6 facts, signed GBP 64.1234, 3 batch rows |

Counts across suites are intentionally not added into a single total; several
are overlapping regression coverage. The first unsandboxed Spark invocation
was blocked from creating its loopback gateway and used a Python environment
without Arrow. The suites were rerun in their declared environments, with
local socket permission for Spark, and all listed Spark/source/replay tests
passed. The first PB10 integration invocation was Docker-sandbox skipped; the
rerun with local Docker access passed 8/8.

## Browser checks and screenshots

The actual application at `http://127.0.0.1:8088/` returned HTTP 200. The
script verified live API values, filtered and reset states, 65-character
product input validation, equal-date validation, no-match empty results,
processed/partially processed/unprocessed labels, cancellation metrics and
normal-operation console/page error count. All five pages were checked at
360, 390 and 430 CSS pixels; the settled closed mobile drawer remained hidden,
and document/main widths matched the viewport.

The desktop Overview capture shows product `85123A`, gross £2,656.41, net
£2,653.46 and filtered daily chart bars. The script also captured one
desktop cancellation page and 15 mobile captures. See `evidence/pb15-*.png`.
