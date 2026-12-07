"""Liveness / readiness probes and a protected Prometheus metrics endpoint."""

import hmac
import logging

from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.http import Http404, HttpResponse, JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

logger = logging.getLogger(__name__)


@never_cache
@require_GET
def liveness(request):
    """Is the process up? Used by Docker / Kubernetes to decide when to restart."""
    return JsonResponse({'status': 'ok'})


@never_cache
@require_GET
def readiness(request):
    """Can the app serve traffic? Checks the database and the cache.

    Returns 503 when a dependency is down so a load balancer stops sending traffic.
    Error details go to the logs, never to the response (no information leak).
    """
    checks = {}

    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
            cursor.fetchone()
        checks['database'] = 'ok'
    except Exception:  # noqa: BLE001 - any failure means "not ready"
        logger.exception('readiness: database check failed')
        checks['database'] = 'error'

    try:
        cache.set('health-check', '1', 5)
        checks['cache'] = 'ok' if cache.get('health-check') == '1' else 'error'
    except Exception:  # noqa: BLE001
        logger.exception('readiness: cache check failed')
        checks['cache'] = 'error'

    healthy = all(value == 'ok' for value in checks.values())
    return JsonResponse(
        {'status': 'ok' if healthy else 'unavailable', 'checks': checks},
        status=200 if healthy else 503,
    )


@never_cache
@require_GET
def metrics(request):
    """Prometheus metrics.

    Production: disabled (404) unless METRICS_TOKEN is set, and then it requires
    `Authorization: Bearer <token>`. Development (DEBUG=True): open.
    """
    from django_prometheus.exports import ExportToDjangoView

    token = settings.METRICS_TOKEN
    if token:
        supplied = request.META.get('HTTP_AUTHORIZATION', '')
        expected = f'Bearer {token}'
        if not hmac.compare_digest(supplied.encode(), expected.encode()):
            return HttpResponse('Unauthorized', status=401, headers={'WWW-Authenticate': 'Bearer'})
    elif not settings.DEBUG:
        raise Http404

    return ExportToDjangoView(request)
