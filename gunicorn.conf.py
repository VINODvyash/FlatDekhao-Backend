"""Gunicorn settings (picked up automatically from the working directory)."""

import os

bind = os.environ.get('GUNICORN_BIND', '0.0.0.0:8000')
# WEB_CONCURRENCY is read by gunicorn itself; default to 3 workers.
workers = int(os.environ.get('WEB_CONCURRENCY', '3'))
timeout = 30
graceful_timeout = 30
# Recycle workers periodically to contain slow memory leaks.
max_requests = 1000
max_requests_jitter = 100
errorlog = '-'
accesslog = None  # structured access logs come from core.observability.AccessLogMiddleware


def child_exit(server, worker):
    """Prometheus multiprocess mode: drop a dead worker's gauges so they don't linger."""
    if os.environ.get('PROMETHEUS_MULTIPROC_DIR'):
        from prometheus_client import multiprocess

        multiprocess.mark_process_dead(worker.pid)
