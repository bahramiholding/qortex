#!/usr/bin/env bash
# Transition wrapper (backup): the real script is infra/scripts/backup.sh. It stays so the nightly cron,
# automatic deploys (deploy.yml) and documented commands keep working unchanged. Client decision 2026-12-16.
exec bash "$(dirname "$0")/infra/scripts/backup.sh" "$@"
