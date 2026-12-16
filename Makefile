# کورتکس پلاس — دستورهای ریشهٔ مونوریپو (پلن بازسازی، فاز ۱). همه از ریشهٔ مخزن اجرا می‌شوند.
# تولید روی سرور همچنان با «sudo bash update.sh» است؛ این‌ها برای توسعه و آزمون‌اند.
SHELL := bash
COMPOSE := docker compose --project-directory . -f infra/compose/docker-compose.prod.yml
RUNNER  := qx-baseline-runner
.PHONY: setup up down test test-core test-budget test-web lint typecheck build migrate-core migrate-budget openapi e2e golden contract runner

setup:            ## وابستگی‌های پایتون (uv) و فرانت (npm) برای توسعه
	uv sync --package qortex-api --group dev
	cd apps/panel && npm ci

up:               ## بالا آوردن کل سامانه (نیاز به .env ریشه، apps/api/.env و apps/budget/.env — bash infra/scripts/setup-env.sh)
	$(COMPOSE) up -d --build
down:
	$(COMPOSE) down

runner:           ## کانتینر آزمون مرجع (Python 3.13، PostgreSQL 16، Redis، Node 22، Playwright)
	docker build -t $(RUNNER) -f tools/predeploy/local/baseline-runner.Dockerfile tools/predeploy/local
test: runner      ## همهٔ آزمون‌ها، همان خط پایهٔ فاز ۰ (docs/baseline.md)
	git archive --prefix=qortex-plus/ -o /tmp/qx-src.tar HEAD
	docker run --rm --shm-size=1g -v /tmp:/host $(RUNNER) bash -c 'cp /host/qx-src.tar /tmp/ && mkdir -p /work && tar -xf /tmp/qx-src.tar -C /work && cd /work/qortex-plus && bash tools/predeploy/local/full-run.sh'
test-core:        ## آزمون‌های بک‌اند (با جانشین‌های _stubs، مثل محیط مرجع)
	cd apps/api && python -m pytest -q tests_predeploy -p no:cacheprovider -rs
test-budget:      ## آزمون‌های بودجه (درون tests_predeploy هسته‌اند)
	cd apps/api && python -m pytest -q tests_predeploy -p no:cacheprovider -k budget
test-web:
	cd apps/panel && npm test
lint:
	ruff check --select F apps/api/app apps/api/alembic apps/api/tests_predeploy apps/api/budget_svc apps/api/budget_alembic tools infra packages
typecheck:
	cd apps/panel && npm run typecheck
build:
	$(COMPOSE) build
migrate-core:     ## مهاجرت‌های هسته روی پایگاه هسته (درون کانتینر api)
	$(COMPOSE) run --rm --no-deps api alembic upgrade head
migrate-budget:   ## مهاجرت‌های بودجه روی qortex_budget (زنجیرهٔ جدا، جدول budget_alembic_version)
	$(COMPOSE) run --rm --no-deps budget alembic upgrade head
openapi:          ## اسنپ‌شات OpenAPI هسته و بودجه (tests/contract/snapshots)
	python tests/contract/snapshot.py openapi
contract:         ## بررسی قرارداد API در برابر اسنپ‌شات خط پایه
	python tests/contract/snapshot.py check
golden:           ## بررسی خروجی‌های مرجع مالی و گزارش
	python tests/golden/finance/make_reference.py --check
	python tests/golden/reports/make_golden.py --check
e2e:              ## آزمون‌های مرورگر (درون کانتینر آزمون مرجع)
	QX_ONLY="build_api auth i18n captcha settings apidemo ensweep mobile build_mock e2e_full demo_sms sweep" $(MAKE) test
