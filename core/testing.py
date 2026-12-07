"""Shared helpers for the API tests."""

from django.core.cache import cache
from rest_framework.test import APITestCase

from accounts.models import User
from properties.models import Property

PASSWORD = 'Str0ngPass!9'


def make_user(username, role='tenant'):
    return User.objects.create_user(
        username=username,
        email=f'{username}@example.com',
        password=PASSWORD,
        role=role,
    )


def property_payload(**overrides):
    data = {
        'title': '2BHK in Kankarbagh',
        'description': 'Near market',
        'property_type': '2BHK',
        'price': '5000000.00',
        'state': 'Bihar',
        'city': 'Patna',
        'area': 'Kankarbagh',
        'sector': 'S1',
        'address': 'Road 4',
        'listing_type': 'sale',
    }
    data.update(overrides)
    return data


def make_property(owner, **overrides):
    return Property.objects.create(owner=owner, **property_payload(**overrides))


class BaseAPITestCase(APITestCase):
    def setUp(self):
        super().setUp()
        cache.clear()  # throttle counters live in the cache; start every test clean

    def login(self, username):
        """Real JWT flow: POST /login/ then send the Bearer token."""
        r = self.client.post(
            '/api/accounts/login/', {'username': username, 'password': PASSWORD}, format='json'
        )
        self.assertEqual(r.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {r.data["access"]}')
