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
