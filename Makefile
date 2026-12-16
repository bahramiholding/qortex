# Qortex Plus - monorepo root commands (restructure phase 1). Run everything from the repository root.
# Production on the server still uses "sudo bash update.sh"; these are for development and testing.
SHELL := bash
COMPOSE := docker compose --project-directory . -f infra/compose/docker-compose.prod.yml
RUNNER  := qx-baseline-runner
.PHONY: setup up down test test-core test-budget test-web lint typecheck build migrate-core migrate-budget openapi e2e golden contract runner

setup:            ## Python (uv) and frontend (npm) dependencies for development
	uv sync --package qortex-api --group dev
	cd apps/panel && npm ci

up:               ## start the whole stack (needs root .env, apps/api/.env and apps/budget/.env - bash infra/scripts/setup-env.sh)
	$(COMPOSE) up -d --build
down:
	$(COMPOSE) down

runner:           ## reference test container (Python 3.13, PostgreSQL 16, Redis, Node 22, Playwright)
	docker build -t $(RUNNER) -f tools/predeploy/local/baseline-runner.Dockerfile tools/predeploy/local
test: runner      ## every test, same as the phase 0 baseline (docs/baseline.md)
	git archive --prefix=qortex-plus/ -o /tmp/qx-src.tar HEAD
	docker run --rm --shm-size=1g -v /tmp:/host $(RUNNER) bash -c 'cp /host/qx-src.tar /tmp/ && mkdir -p /work && tar -xf /tmp/qx-src.tar -C /work && cd /work/qortex-plus && bash tools/predeploy/local/full-run.sh'
test-core:        ## backend tests (with the _stubs stand-ins, like the reference environment)
	cd apps/api && python -m pytest -q tests_predeploy -p no:cacheprovider -rs
test-budget:      ## budget tests (they live in the core tests_predeploy)
	cd apps/api && python -m pytest -q tests_predeploy -p no:cacheprovider -k budget
test-web:
	cd apps/panel && npm test
lint:
	ruff check --select F apps/api/app apps/api/alembic apps/api/tests_predeploy apps/api/budget_svc apps/api/budget_alembic tools infra packages
typecheck:
	cd apps/panel && npm run typecheck
build:
	$(COMPOSE) build
migrate-core:     ## core migrations on the core database (inside the api container)
	$(COMPOSE) run --rm --no-deps api alembic upgrade head
migrate-budget:   ## budget migrations on qortex_budget (separate chain, budget_alembic_version table)
	$(COMPOSE) run --rm --no-deps budget alembic upgrade head
openapi:          ## core and budget OpenAPI snapshot (tests/contract/snapshots)
	python tests/contract/snapshot.py openapi
contract:         ## check the API contract against the baseline snapshot
	python tests/contract/snapshot.py check
golden:           ## check the financial and report reference outputs
	python tests/golden/finance/make_reference.py --check
	python tests/golden/reports/make_golden.py --check
e2e:              ## browser tests (inside the reference test container)
	QX_ONLY="build_api auth i18n captcha settings apidemo ensweep mobile build_mock e2e_full demo_sms sweep" $(MAKE) test
