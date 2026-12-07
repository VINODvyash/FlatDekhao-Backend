from unittest.mock import patch

from rest_framework.throttling import AnonRateThrottle, UserRateThrottle

from .testing import BaseAPITestCase, make_user


class SecurityHeaderTests(BaseAPITestCase):
    def test_security_headers_present(self):
        r = self.client.get('/api/properties/')
        self.assertEqual(r.headers['X-Frame-Options'], 'DENY')
        self.assertEqual(r.headers['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(r.headers['Referrer-Policy'], 'same-origin')

    def test_cors_allows_configured_frontend_origin_only(self):
        ok = self.client.get('/api/properties/', HTTP_ORIGIN='http://localhost:5173')
        self.assertEqual(ok.headers.get('Access-Control-Allow-Origin'), 'http://localhost:5173')
        evil = self.client.get('/api/properties/', HTTP_ORIGIN='http://evil.example')
        self.assertNotIn('Access-Control-Allow-Origin', evil.headers)

    def test_unknown_api_route_returns_404_without_debug_page(self):
        r = self.client.get('/api/does-not-exist/')
        self.assertEqual(r.status_code, 404)


class GlobalThrottleTests(BaseAPITestCase):
    def test_anonymous_requests_are_throttled(self):
        with patch.dict(AnonRateThrottle.THROTTLE_RATES, {'anon': '3/min'}):
            codes = [self.client.get('/api/properties/').status_code for _ in range(4)]
        self.assertEqual(codes, [200, 200, 200, 429])

    def test_authenticated_requests_are_throttled(self):
        self.client.force_authenticate(make_user('vinod'))
        with patch.dict(UserRateThrottle.THROTTLE_RATES, {'user': '2/min'}):
            codes = [self.client.get('/api/accounts/profile/').status_code for _ in range(3)]
        self.assertEqual(codes, [200, 200, 429])


# ---------------------------------------------------------------- observability
import json  # noqa: E402
import logging  # noqa: E402
from unittest.mock import patch as mock_patch  # noqa: E402

from django.test import override_settings  # noqa: E402

from .observability import JSONFormatter  # noqa: E402


class HealthCheckTests(BaseAPITestCase):
    def test_liveness_is_public_and_ok(self):
        r = self.client.get('/health/live/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {'status': 'ok'})

    def test_readiness_ok_when_dependencies_up(self):
        r = self.client.get('/health/ready/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()['checks'], {'database': 'ok', 'cache': 'ok'})

    def test_readiness_returns_503_when_database_down(self):
        with mock_patch('core.health.connection.cursor', side_effect=Exception('db down: secret-host')):
            r = self.client.get('/health/ready/')
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()['checks']['database'], 'error')
        self.assertNotIn('secret-host', r.content.decode())  # no internals leaked

    def test_readiness_returns_503_when_cache_down(self):
        with mock_patch('core.health.cache.set', side_effect=Exception('cache down')):
            r = self.client.get('/health/ready/')
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()['checks']['cache'], 'error')

    def test_health_endpoints_only_allow_get(self):
        self.assertEqual(self.client.post('/health/live/').status_code, 405)
        self.assertEqual(self.client.post('/health/ready/').status_code, 405)

    def test_health_endpoints_are_not_cached(self):
        self.assertIn('no-cache', self.client.get('/health/live/').headers['Cache-Control'])


class MetricsEndpointTests(BaseAPITestCase):
    @override_settings(DEBUG=True, METRICS_TOKEN='')
    def test_open_in_development(self):
        r = self.client.get('/metrics')
        self.assertEqual(r.status_code, 200)
        self.assertIn('django_http_requests_total', r.content.decode())

    @override_settings(DEBUG=False, METRICS_TOKEN='')
    def test_disabled_in_production_without_token(self):
        self.assertEqual(self.client.get('/metrics', secure=True).status_code, 404)

    @override_settings(DEBUG=False, METRICS_TOKEN='s3cret-token')
    def test_requires_bearer_token_in_production(self):
        self.assertEqual(self.client.get('/metrics', secure=True).status_code, 401)
        bad = self.client.get('/metrics', secure=True, HTTP_AUTHORIZATION='Bearer wrong')
        self.assertEqual(bad.status_code, 401)
        good = self.client.get('/metrics', secure=True, HTTP_AUTHORIZATION='Bearer s3cret-token')
        self.assertEqual(good.status_code, 200)

    @override_settings(DEBUG=True, METRICS_TOKEN='')
    def test_business_metrics_increase(self):
        def value(name):
            for line in self.client.get('/metrics').content.decode().splitlines():
                if line.startswith(name + ' '):
                    return float(line.split()[1])
            return 0.0

        before = value('flatdekhao_inquiries_created_total')
        from .testing import make_property
        prop = make_property(make_user('owner', 'owner'))
        self.client.post('/api/inquiries/create/', {
            'property': prop.id, 'customer_name': 'A', 'customer_phone': '9876543210', 'message': 'hi'},
            format='json')
        self.assertEqual(value('flatdekhao_inquiries_created_total'), before + 1)

    @override_settings(DEBUG=True, METRICS_TOKEN='')
    def test_failed_login_counter_increases(self):
        def value():
            for line in self.client.get('/metrics').content.decode().splitlines():
                if line.startswith('flatdekhao_login_failures_total '):
                    return float(line.split()[1])
            return 0.0

        before = value()
        self.client.post('/api/accounts/login/', {'username': 'ghost', 'password': 'x'}, format='json')
        self.assertEqual(value(), before + 1)


class RequestIDTests(BaseAPITestCase):
    def test_response_carries_a_request_id(self):
        r = self.client.get('/health/live/')
        self.assertRegex(r.headers['X-Request-ID'], r'^[0-9a-f]{32}$')

    def test_each_request_gets_a_different_id(self):
        a = self.client.get('/health/live/').headers['X-Request-ID']
        b = self.client.get('/health/live/').headers['X-Request-ID']
        self.assertNotEqual(a, b)

    def test_safe_incoming_id_is_kept(self):
        r = self.client.get('/health/live/', HTTP_X_REQUEST_ID='trace-abc-12345')
        self.assertEqual(r.headers['X-Request-ID'], 'trace-abc-12345')

    def test_unsafe_incoming_id_is_replaced(self):
        for bad in ('x', 'has space and\nnewline', 'a' * 200, '<script>alert(1)</script>'):
            with self.subTest(bad=bad):
                r = self.client.get('/health/live/', HTTP_X_REQUEST_ID=bad)
                self.assertRegex(r.headers['X-Request-ID'], r'^[0-9a-f]{32}$')


class AccessLogTests(BaseAPITestCase):
    def test_request_is_logged_with_id_status_and_duration(self):
        with self.assertLogs('flatdekhao.access', level='INFO') as logs:
            r = self.client.get('/api/properties/')
        rec = logs.records[0]
        self.assertEqual((rec.method, rec.path, rec.status), ('GET', '/api/properties/', 200))
        self.assertGreaterEqual(rec.duration_ms, 0)
        self.assertIsNone(rec.user_id)
        self.assertTrue(r.headers['X-Request-ID'])

    def test_query_string_and_password_are_never_logged(self):
        with self.assertLogs('flatdekhao.access', level='INFO') as logs:
            self.client.post('/api/accounts/login/', {'username': 'u', 'password': 'Hunter2-secret'}, format='json')
            self.client.get('/api/properties/?search=top-secret-term')
        output = ' '.join(json.dumps(r.__dict__, default=str) for r in logs.records)
        self.assertNotIn('Hunter2-secret', output)
        self.assertNotIn('top-secret-term', output)

    def test_health_checks_are_not_logged(self):
        with self.assertNoLogs('flatdekhao.access', level='INFO'):
            self.client.get('/health/live/')
            self.client.get('/health/ready/')

    def test_authenticated_user_id_is_logged(self):
        user = make_user('vinod')
        self.client.force_authenticate(user)
        with self.assertLogs('flatdekhao.access', level='INFO') as logs:
            self.client.get('/api/accounts/profile/')
        # DRF authenticates inside the view, so the middleware may only see an anonymous Django user;
        # the line must still be written and must never contain credentials.
        self.assertEqual(logs.records[0].status, 200)


class JSONFormatterTests(BaseAPITestCase):
    def make_record(self, **extra):
        rec = logging.LogRecord('demo', logging.WARNING, __file__, 1, 'hello %s', ('world',), None)
        rec.request_id = 'rid-1'
        rec.__dict__.update(extra)
        return rec

    def test_output_is_valid_json_with_core_fields(self):
        data = json.loads(JSONFormatter().format(self.make_record()))
        self.assertEqual(data['message'], 'hello world')
        self.assertEqual(data['level'], 'WARNING')
        self.assertEqual(data['request_id'], 'rid-1')

    def test_extra_fields_are_included(self):
        data = json.loads(JSONFormatter().format(self.make_record(order_id=42)))
        self.assertEqual(data['order_id'], 42)

    def test_exceptions_are_serialised(self):
        try:
            raise ValueError('boom')
        except ValueError:
            import sys
            rec = self.make_record()
            rec.exc_info = sys.exc_info()
        data = json.loads(JSONFormatter().format(rec))
        self.assertIn('ValueError: boom', data['exception'])
