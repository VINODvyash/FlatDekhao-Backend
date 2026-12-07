"""Request IDs, structured JSON logging and request logging middleware."""

import contextvars
import json
import logging
import re
import time
import uuid

request_id_var = contextvars.ContextVar('request_id', default='-')

# Accept an incoming id from a trusted proxy only if it looks safe (prevents log injection).
_SAFE_REQUEST_ID = re.compile(r'^[A-Za-z0-9._\-]{8,64}$')

access_logger = logging.getLogger('flatdekhao.access')


class RequestIDFilter(logging.Filter):
    """Adds the current request id to every log record."""

    def filter(self, record):
        record.request_id = request_id_var.get()
        return True


class JSONFormatter(logging.Formatter):
    """One JSON object per line: easy to ship to Loki, ELK, CloudWatch, etc."""

    RESERVED = {
        'name', 'msg', 'args', 'levelname', 'levelno', 'pathname', 'filename', 'module',
        'exc_info', 'exc_text', 'stack_info', 'lineno', 'funcName', 'created', 'msecs',
        'relativeCreated', 'thread', 'threadName', 'processName', 'process', 'message',
        'taskName', 'request_id', 'asctime', 'request',
    }

    def format(self, record):
        payload = {
            'time': self.formatTime(record, '%Y-%m-%dT%H:%M:%S%z'),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'request_id': getattr(record, 'request_id', '-'),
        }
        for key, value in record.__dict__.items():  # extra={...} fields
            if key not in self.RESERVED and not key.startswith('_'):
                payload[key] = value
        if record.exc_info:
            payload['exception'] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


class RequestIDMiddleware:
    """Gives every request an id, returns it as X-Request-ID, and tags all logs with it."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = request.META.get('HTTP_X_REQUEST_ID', '')
        request_id = incoming if _SAFE_REQUEST_ID.match(incoming) else uuid.uuid4().hex
        request.request_id = request_id
        token = request_id_var.set(request_id)
        try:
            response = self.get_response(request)
        finally:
            request_id_var.reset(token)
        response['X-Request-ID'] = request_id
        return response


class AccessLogMiddleware:
    """One structured log line per request: method, path, status, duration, user.

    Health checks and metrics scrapes are skipped so they do not drown real traffic.
    Query strings and bodies are never logged (they can contain passwords and tokens).
    """

    SKIP_PREFIXES = ('/health/', '/metrics')

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.perf_counter()
        response = self.get_response(request)
        if not request.path.startswith(self.SKIP_PREFIXES):
            user = getattr(request, 'user', None)
            access_logger.info(
                'request',
                extra={
                    'method': request.method,
                    'path': request.path,
                    'status': response.status_code,
                    'duration_ms': round((time.perf_counter() - started) * 1000, 2),
                    'user_id': user.pk if getattr(user, 'is_authenticated', False) else None,
                },
            )
        return response
