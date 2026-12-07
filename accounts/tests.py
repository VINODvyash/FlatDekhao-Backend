from unittest.mock import patch

from core.testing import PASSWORD, BaseAPITestCase, make_user
from core.throttles import LoginThrottle, PasswordThrottle, RegisterThrottle

from .models import User

REGISTER = '/api/accounts/register/'


def register_payload(**overrides):
    data = {'username': 'vinod', 'email': 'v@example.com', 'password': PASSWORD}
    data.update(overrides)
    return data


class RegisterTests(BaseAPITestCase):
    def test_register_success_returns_201_and_hashes_password(self):
        r = self.client.post(REGISTER, register_payload(), format='json')
        self.assertEqual(r.status_code, 201)
        self.assertNotIn('password', r.data['user'])
        user = User.objects.get(username='vinod')
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertEqual(user.role, 'tenant')  # default role

    def test_duplicate_username_returns_400(self):
        make_user('vinod')
        r = self.client.post(REGISTER, register_payload(email='new@example.com'), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('username', r.data)

    def test_duplicate_email_returns_400_case_insensitive(self):
        make_user('someone')  # someone@example.com
        r = self.client.post(REGISTER, register_payload(email='SOMEONE@example.com'), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('email', r.data)

    def test_missing_email_returns_400_not_500(self):
        data = register_payload()
        del data['email']
        r = self.client.post(REGISTER, data, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('email', r.data)

    def test_weak_password_rejected(self):
        for bad in ('1', 'password', '12345678'):
            with self.subTest(password=bad):
                r = self.client.post(REGISTER, register_payload(password=bad), format='json')
                self.assertEqual(r.status_code, 400)
                self.assertIn('password', r.data)
        self.assertFalse(User.objects.exists())

    def test_cannot_self_register_as_admin(self):
        r = self.client.post(REGISTER, register_payload(role='admin'), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('role', r.data)
        self.assertFalse(User.objects.filter(role='admin').exists())

    def test_owner_role_allowed(self):
        r = self.client.post(REGISTER, register_payload(role='owner'), format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(User.objects.get().role, 'owner')

    def test_invalid_phone_rejected(self):
        r = self.client.post(REGISTER, register_payload(phone='abc'), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('phone', r.data)

    def test_register_is_rate_limited(self):
        with patch.dict(RegisterThrottle.THROTTLE_RATES, {'register': '2/min'}):
            codes = [
                self.client.post(
                    REGISTER,
                    register_payload(username=f'u{i}', email=f'u{i}@example.com'),
                    format='json',
                ).status_code
                for i in range(3)
            ]
        self.assertEqual(codes, [201, 201, 429])


class LoginAndTokenTests(BaseAPITestCase):
    def test_login_returns_access_and_refresh(self):
        make_user('vinod')
        r = self.client.post('/api/accounts/login/', {'username': 'vinod', 'password': PASSWORD}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.data)
        self.assertIn('refresh', r.data)

    def test_wrong_password_returns_401(self):
        make_user('vinod')
        r = self.client.post('/api/accounts/login/', {'username': 'vinod', 'password': 'bad'}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_unknown_user_returns_401(self):
        r = self.client.post('/api/accounts/login/', {'username': 'ghost', 'password': 'x'}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_login_is_rate_limited(self):
        make_user('vinod')
        with patch.dict(LoginThrottle.THROTTLE_RATES, {'login': '3/min'}):
            bad_login = {'username': 'vinod', 'password': 'bad'}
            codes = [
                self.client.post('/api/accounts/login/', bad_login, format='json').status_code
                for _ in range(4)
            ]
        self.assertEqual(codes, [401, 401, 401, 429])

    def test_refresh_token_issues_new_access_token(self):
        make_user('vinod')
        refresh = self.client.post(
            '/api/accounts/login/', {'username': 'vinod', 'password': PASSWORD}, format='json'
        ).data['refresh']
        r = self.client.post('/api/accounts/token/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.data)

    def test_access_token_cannot_be_used_as_refresh(self):
        make_user('vinod')
        access = self.client.post(
            '/api/accounts/login/', {'username': 'vinod', 'password': PASSWORD}, format='json'
        ).data['access']
        r = self.client.post('/api/accounts/token/refresh/', {'refresh': access}, format='json')
        self.assertEqual(r.status_code, 401)


class ProfileTests(BaseAPITestCase):
    def test_profile_requires_token(self):
        self.assertEqual(self.client.get('/api/accounts/profile/').status_code, 401)

    def test_garbage_token_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION='Bearer not.a.token')
        self.assertEqual(self.client.get('/api/accounts/profile/').status_code, 401)

    def test_profile_with_real_login_token(self):
        make_user('vinod', role='owner')
        self.login('vinod')
        r = self.client.get('/api/accounts/profile/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['username'], 'vinod')
        self.assertEqual(r.data['role'], 'owner')
        self.assertNotIn('password', r.data)


def login_tokens(client, username='vinod', password=PASSWORD):
    r = client.post('/api/accounts/login/', {'username': username, 'password': password}, format='json')
    return r


class RefreshRotationTests(BaseAPITestCase):
    """Refresh tokens are single-use: a stolen one dies when the real user refreshes."""

    def setUp(self):
        super().setUp()
        make_user('vinod')

    def test_refresh_returns_a_new_refresh_token(self):
        old = login_tokens(self.client).data['refresh']
        r = self.client.post('/api/accounts/token/refresh/', {'refresh': old}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertIn('refresh', r.data)
        self.assertNotEqual(r.data['refresh'], old)

    def test_old_refresh_token_cannot_be_reused(self):
        old = login_tokens(self.client).data['refresh']
        self.client.post('/api/accounts/token/refresh/', {'refresh': old}, format='json')
        r = self.client.post('/api/accounts/token/refresh/', {'refresh': old}, format='json')
        self.assertEqual(r.status_code, 401)


class LogoutTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        make_user('vinod')
        make_user('mallory')

    def authed_tokens(self, username='vinod'):
        tokens = login_tokens(self.client, username).data
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tokens["access"]}')
        return tokens

    def test_logout_requires_auth(self):
        r = self.client.post('/api/accounts/logout/', {'refresh': 'x'}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_logout_revokes_refresh_token(self):
        tokens = self.authed_tokens()
        r = self.client.post('/api/accounts/logout/', {'refresh': tokens['refresh']}, format='json')
        self.assertEqual(r.status_code, 200)
        r = self.client.post('/api/accounts/token/refresh/', {'refresh': tokens['refresh']}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_logout_requires_refresh_token_in_body(self):
        self.authed_tokens()
        self.assertEqual(self.client.post('/api/accounts/logout/', {}, format='json').status_code, 400)

    def test_logout_with_garbage_token_returns_400(self):
        self.authed_tokens()
        r = self.client.post('/api/accounts/logout/', {'refresh': 'garbage'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_cannot_revoke_another_users_token(self):
        victim_refresh = login_tokens(self.client, 'vinod').data['refresh']
        self.authed_tokens('mallory')
        r = self.client.post('/api/accounts/logout/', {'refresh': victim_refresh}, format='json')
        self.assertEqual(r.status_code, 400)
        # victim's token still works
        self.client.credentials()
        r = self.client.post('/api/accounts/token/refresh/', {'refresh': victim_refresh}, format='json')
        self.assertEqual(r.status_code, 200)


class ChangePasswordTests(BaseAPITestCase):
    URL = '/api/accounts/change-password/'
    NEW = 'An0ther-Str0ng-Pass'

    def setUp(self):
        super().setUp()
        make_user('vinod')

    def authed(self):
        tokens = login_tokens(self.client).data
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {tokens["access"]}')
        return tokens

    def test_requires_auth(self):
        r = self.client.post(self.URL, {'old_password': PASSWORD, 'new_password': self.NEW}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_wrong_old_password_rejected(self):
        self.authed()
        r = self.client.post(self.URL, {'old_password': 'nope', 'new_password': self.NEW}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('old_password', r.data)

    def test_weak_new_password_rejected(self):
        self.authed()
        for bad in ('short', '1234567890', 'qwertyuiop'):
            with self.subTest(new=bad):
                r = self.client.post(self.URL, {'old_password': PASSWORD, 'new_password': bad}, format='json')
                self.assertEqual(r.status_code, 400)
                self.assertIn('new_password', r.data)

    def test_new_password_must_differ(self):
        self.authed()
        r = self.client.post(self.URL, {'old_password': PASSWORD, 'new_password': PASSWORD}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_missing_fields_return_400(self):
        self.authed()
        r = self.client.post(self.URL, {}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('old_password', r.data)
        self.assertIn('new_password', r.data)

    def test_success_changes_password_and_revokes_old_sessions(self):
        tokens = self.authed()
        r = self.client.post(self.URL, {'old_password': PASSWORD, 'new_password': self.NEW}, format='json')
        self.assertEqual(r.status_code, 200)

        # old refresh token (a "stolen session") is dead
        self.client.credentials()
        r = self.client.post('/api/accounts/token/refresh/', {'refresh': tokens['refresh']}, format='json')
        self.assertEqual(r.status_code, 401)
        # old password no longer logs in, new one does
        self.assertEqual(login_tokens(self.client, password=PASSWORD).status_code, 401)
        self.assertEqual(login_tokens(self.client, password=self.NEW).status_code, 200)

    def test_is_rate_limited(self):
        self.authed()
        with patch.dict(PasswordThrottle.THROTTLE_RATES, {'password': '2/min'}):
            codes = [
                self.client.post(self.URL, {'old_password': 'bad', 'new_password': self.NEW}, format='json').status_code
                for _ in range(3)
            ]
        self.assertEqual(codes, [400, 400, 429])
