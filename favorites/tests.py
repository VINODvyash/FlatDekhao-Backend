from core.testing import BaseAPITestCase, make_property, make_user

from .models import Favorite


class FavoriteTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user('owner', 'owner')
        self.user = make_user('tenant')
        self.prop = make_property(self.owner)

    def test_all_endpoints_require_auth(self):
        self.assertEqual(self.client.post(f'/api/favorites/add/{self.prop.id}/').status_code, 401)
        self.assertEqual(self.client.get('/api/favorites/').status_code, 401)
        self.assertEqual(self.client.delete(f'/api/favorites/remove/{self.prop.id}/').status_code, 401)

    def test_add_favorite(self):
        self.client.force_authenticate(self.user)
        r = self.client.post(f'/api/favorites/add/{self.prop.id}/')
        self.assertEqual(r.status_code, 201)
        self.assertTrue(Favorite.objects.filter(user=self.user, property=self.prop).exists())

    def test_add_is_idempotent_no_duplicates(self):
        self.client.force_authenticate(self.user)
        self.client.post(f'/api/favorites/add/{self.prop.id}/')
        r = self.client.post(f'/api/favorites/add/{self.prop.id}/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['message'], 'Already in favorites')
        self.assertEqual(Favorite.objects.count(), 1)

    def test_add_unknown_property_returns_404_not_500(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post('/api/favorites/add/99999/').status_code, 404)

    def test_list_only_returns_my_favorites(self):
        other_user = make_user('someone')
        Favorite.objects.create(user=other_user, property=self.prop)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get('/api/favorites/').data['count'], 0)
        self.client.post(f'/api/favorites/add/{self.prop.id}/')
        r = self.client.get('/api/favorites/')
        self.assertEqual(r.data['count'], 1)
        self.assertEqual(r.data['results'][0]['property_title'], self.prop.title)

    def test_remove_favorite(self):
        Favorite.objects.create(user=self.user, property=self.prop)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.delete(f'/api/favorites/remove/{self.prop.id}/').status_code, 200)
        self.assertFalse(Favorite.objects.exists())

    def test_cannot_remove_another_users_favorite(self):
        Favorite.objects.create(user=make_user('someone'), property=self.prop)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.delete(f'/api/favorites/remove/{self.prop.id}/').status_code, 404)
        self.assertEqual(Favorite.objects.count(), 1)

    def test_deleting_property_removes_its_favorites(self):
        Favorite.objects.create(user=self.user, property=self.prop)
        self.prop.delete()
        self.assertFalse(Favorite.objects.exists())
