FROM public.ecr.aws/docker/library/postgres:16-bookworm AS pg
FROM public.ecr.aws/docker/library/node:22-slim AS node
FROM public.ecr.aws/docker/library/docker:cli AS dockercli
# Python 3.13: the frozen licensing/user_management/tickets fingerprints (tests_predeploy/data/*_fingerprint.json)
# were produced with 3.13's ast.dump format; under 3.12 every hash differs (verified 2026-12-16: 3.13.18 -> 0 diffs).
FROM public.ecr.aws/docker/library/python:3.13-bookworm
COPY --from=pg /usr/lib/postgresql /usr/lib/postgresql
COPY --from=pg /usr/share/postgresql /usr/share/postgresql
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
# docker CLI + compose plugin only (no daemon): `docker compose config` checks in test_v8310_phase1 and monlive/W09
COPY --from=dockercli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=dockercli /usr/local/libexec/docker/cli-plugins /usr/local/libexec/docker/cli-plugins
RUN ln -s /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && apt-get update && apt-get install -y --no-install-recommends redis-server libicu72 libllvm14 openssl cron zstd postgresql-client-common \
 && rm -rf /var/lib/apt/lists/* \
 && for b in psql pg_dump pg_restore pg_isready createdb dropdb; do ln -sf /usr/lib/postgresql/16/bin/$b /usr/local/bin/$b; done
# sandbox profile (matches the v8.4.2 report environment: no FastAPI / SQLAlchemy / pydantic_settings)
RUN pip install --no-cache-dir pytest==9.1.1 pytest-asyncio==1.4.0 pyyaml==6.0.2 numpy==2.1.1 scipy==1.14.1 \
    openpyxl==3.1.5 PyJWT==2.15.1 cryptography==50.0.1 pillow==12.3.0 pydantic==2.12.5 "redis[hiredis]==5.1.0" \
    bcrypt==5.0.0 pyotp==2.9.0 httpx==0.28.1 requests==2.34.2 ruff \
    starlette==1.7.0 uvicorn==0.30.6 jsonschema==4.23.0
# starlette/uvicorn only for the browser e2e fake servers (run_i18n_e2e.py, site-test); FastAPI stays absent so
# backend tests keep using tests_predeploy/_stubs, as in the reference environment.
RUN mkdir -p /opt/npm-tools && cd /opt/npm-tools && npm init -y >/dev/null \
 && npm install --no-audit --no-fund esbuild tsx typescript@5 react@19 react-dom@19 tailwindcss@4 @tailwindcss/postcss postcss
RUN pip install --no-cache-dir playwright && playwright install --with-deps chromium || echo "PLAYWRIGHT_FAILED"
ENV PATH="/opt/npm-tools/node_modules/.bin:${PATH}"
WORKDIR /work
