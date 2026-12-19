#!/usr/bin/env bash
# Transition wrapper: the real script is infra/monitoring/health-alert.sh. A health-alert cron line installed
# earlier with --install points at this path.
exec bash "$(dirname "$0")/../../infra/monitoring/health-alert.sh" "$@"
