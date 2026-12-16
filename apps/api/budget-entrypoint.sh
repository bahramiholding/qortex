#!/bin/sh
set -e
cd "$(dirname "$0")"
# The api image root (/app) on the Python import path (v8.2; since phase 3 the image is shared by core and budget):
# alembic/env.py and migration 022 need the budget_svc package. Without it "alembic upgrade head" failed with
# ModuleNotFoundError: No module named 'budget_svc' and the container restarted.
case ":${PYTHONPATH:-}:" in
  *":$PWD:"*) ;;
  *) PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"; export PYTHONPATH ;;
esac
python -m budget_svc.tools.ensure_db
# Restructure phase 3: the budget chain inside the api image, on qortex_budget (ALEMBIC_CONFIG selects this chain)
ALEMBIC_CONFIG=budget_alembic.ini alembic upgrade head
exec uvicorn budget_svc.main:app --host 0.0.0.0 --port 8100 --workers "${BUDGET_WORKERS:-2}" --proxy-headers --forwarded-allow-ips='*'
