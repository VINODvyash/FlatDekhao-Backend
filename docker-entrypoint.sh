#!/bin/sh
set -e

# Prometheus multiprocess mode: every gunicorn worker writes its metrics to this directory and
# /metrics merges them. It must start empty so stale files from a previous run are not counted.
if [ -n "${PROMETHEUS_MULTIPROC_DIR:-}" ]; then
    rm -rf "$PROMETHEUS_MULTIPROC_DIR"
    mkdir -p "$PROMETHEUS_MULTIPROC_DIR"
fi

# Apply database migrations on start (set RUN_MIGRATIONS=0 to skip, e.g. when running several replicas).
if [ "${RUN_MIGRATIONS:-1}" = "1" ]; then
    python manage.py migrate --noinput
fi

exec "$@"
