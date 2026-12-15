FROM public.ecr.aws/docker/library/postgres:16-bookworm AS pg
FROM public.ecr.aws/docker/library/node:22-slim AS node
FROM public.ecr.aws/docker/library/python:3.12-bookworm
COPY --from=pg /usr/lib/postgresql /usr/lib/postgresql
COPY --from=pg /usr/share/postgresql /usr/share/postgresql
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
 && apt-get update && apt-get install -y --no-install-recommends redis-server libicu72 libllvm14 openssl cron zstd postgresql-client-common \
 && rm -rf /var/lib/apt/lists/* \
 && for b in psql pg_dump pg_restore pg_isready createdb dropdb; do ln -sf /usr/lib/postgresql/16/bin/$b /usr/local/bin/$b; done
# sandbox profile (matches the v8.4.2 report environment: no FastAPI / SQLAlchemy / pydantic_settings)
RUN pip install --no-cache-dir pytest==9.1.1 pytest-asyncio==1.4.0 pyyaml==6.0.2 numpy==2.1.1 scipy==1.14.1 \
    openpyxl==3.1.5 PyJWT==2.15.1 cryptography==50.0.1 pillow==12.3.0 pydantic==2.12.5 "redis[hiredis]==5.1.0" \
    bcrypt==5.0.0 pyotp==2.9.0 httpx==0.28.1 requests==2.34.2 ruff
RUN mkdir -p /opt/npm-tools && cd /opt/npm-tools && npm init -y >/dev/null \
 && npm install --no-audit --no-fund esbuild tsx typescript react@19 react-dom@19 tailwindcss@4 @tailwindcss/postcss postcss
RUN pip install --no-cache-dir playwright && playwright install --with-deps chromium || echo "PLAYWRIGHT_FAILED"
WORKDIR /work
