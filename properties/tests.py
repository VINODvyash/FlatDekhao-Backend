import io
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from PIL import Image

from core.testing import BaseAPITestCase, make_property, make_user, property_payload
from inquiries.models import Inquiry

from .models import Property, PropertyImage

LIST = '/api/properties/'


def png_bytes(extra_padding=0):
    buf = io.BytesIO()
    Image.new('RGB', (4, 4), 'red').save(buf, 'PNG')
    return buf.getvalue() + b'\0' * extra_padding


class PropertyCreateTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user('owner', 'owner')
        self.tenant = make_user('tenant', 'tenant')

    def test_create_requires_auth(self):
        r = self.client.post('/api/properties/create/', property_payload(), format='json')
        self.assertEqual(r.status_code, 401)

    def test_tenant_cannot_create_listing(self):
        self.client.force_authenticate(self.tenant)
        r = self.client.post('/api/properties/create/', property_payload(), format='json')
        self.assertEqual(r.status_code, 403)
        self.assertFalse(Property.objects.exists())

    def test_create_sets_owner_from_token_not_body(self):
        self.client.force_authenticate(self.owner)
        r = self.client.post(
            '/api/properties/create/', property_payload(owner=self.tenant.id), format='json'
        )
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Property.objects.get().owner, self.owner)

    def test_missing_required_field_returns_400(self):
        self.client.force_authenticate(self.owner)
        data = property_payload()
        del data['title']
        r = self.client.post('/api/properties/create/', data, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('title', r.data)

    def test_negative_or_zero_price_rejected(self):
        self.client.force_authenticate(self.owner)
        for bad in ('-5', '0'):
            with self.subTest(price=bad):
                r = self.client.post('/api/properties/create/', property_payload(price=bad), format='json')
                self.assertEqual(r.status_code, 400)
                self.assertIn('price', r.data)

    def test_negative_bedrooms_rejected(self):
        self.client.force_authenticate(self.owner)
        r = self.client.post('/api/properties/create/', property_payload(bedrooms=-1), format='json')
        self.assertEqual(r.status_code, 400)


class PropertyListTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user('owner', 'owner')
        self.cheap = make_property(self.owner, title='Cheap flat', price='1000000', city='Patna', state='Bihar')
        self.mid = make_property(self.owner, title='Mid villa', price='5000000', city='Gaya', state='Bihar',
                                 property_type='Villa', listing_type='rent', sector='Green Park')
        self.pricey = make_property(self.owner, title='Pricey 3BHK', price='9000000', city='Delhi', state='Delhi')
        self.sold = make_property(self.owner, title='Sold one', status='sold')

    def titles(self, query=''):
        r = self.client.get(f'{LIST}{query}')
        self.assertEqual(r.status_code, 200, r.data)
        return [p['title'] for p in r.data['results']]

    def test_list_is_public_and_hides_sold(self):
        titles = self.titles()
        self.assertEqual(len(titles), 3)
        self.assertNotIn('Sold one', titles)

    def test_response_is_paginated(self):
        r = self.client.get(LIST)
        for key in ('count', 'next', 'previous', 'results'):
            self.assertIn(key, r.data)
        self.assertEqual(r.data['count'], 3)

    def test_page_size_param_and_next_page(self):
        r = self.client.get(f'{LIST}?page_size=2')
        self.assertEqual(len(r.data['results']), 2)
        self.assertIsNotNone(r.data['next'])
        r2 = self.client.get(f'{LIST}?page_size=2&page=2')
        self.assertEqual(len(r2.data['results']), 1)

    def test_page_out_of_range_returns_404(self):
        self.assertEqual(self.client.get(f'{LIST}?page=99').status_code, 404)

    def test_filter_city_is_case_insensitive(self):
        self.assertEqual(self.titles('?city=patna'), ['Cheap flat'])

    def test_filter_state(self):
        self.assertEqual(sorted(self.titles('?state=Bihar')), ['Cheap flat', 'Mid villa'])

    def test_filter_property_type_and_listing_type(self):
        self.assertEqual(self.titles('?property_type=Villa'), ['Mid villa'])
        self.assertEqual(self.titles('?listing_type=rent'), ['Mid villa'])

    def test_search_matches_title_city_and_sector(self):
        self.assertEqual(self.titles('?search=cheap'), ['Cheap flat'])
        self.assertEqual(self.titles('?search=gaya'), ['Mid villa'])
        self.assertEqual(self.titles('?search=green'), ['Mid villa'])

    def test_price_range(self):
        self.assertEqual(self.titles('?min_price=2000000&max_price=6000000'), ['Mid villa'])
        self.assertEqual(self.titles('?min_price=6000000'), ['Pricey 3BHK'])

    def test_price_range_boundaries_are_inclusive(self):
        self.assertEqual(self.titles('?min_price=5000000&max_price=5000000'), ['Mid villa'])

    def test_sorting(self):
        self.assertEqual(self.titles('?sort=price_low'), ['Cheap flat', 'Mid villa', 'Pricey 3BHK'])
        self.assertEqual(self.titles('?sort=price_high'), ['Pricey 3BHK', 'Mid villa', 'Cheap flat'])
        self.assertEqual(self.titles('?sort=newest')[0], 'Pricey 3BHK')

    def test_invalid_query_params_return_400(self):
        for q in ('?min_price=abc', '?max_price=NaN', '?min_price=-1', '?sort=banana',
                  '?min_price=9&max_price=1'):
            with self.subTest(q=q):
                self.assertEqual(self.client.get(f'{LIST}{q}').status_code, 400)

    def test_sql_injection_attempt_is_harmless(self):
        r = self.client.get(f"{LIST}?city=' OR 1=1 --")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['count'], 0)

    def test_list_query_count_does_not_grow_with_rows(self):
        def count_queries():
            with CaptureQueriesContext(connection) as ctx:
                self.assertEqual(self.client.get(LIST).status_code, 200)
            return len(ctx)

        for p in (self.cheap, self.mid, self.pricey):
            PropertyImage.objects.create(property=p, image='property_images/x.png')
        baseline = count_queries()
        for i in range(5):
            p = make_property(self.owner, title=f'extra {i}')
            PropertyImage.objects.create(property=p, image='property_images/y.png')
        self.assertEqual(count_queries(), baseline)  # no N+1


class PropertyDetailTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user('owner', 'owner')
        self.prop = make_property(self.owner)

    def test_detail_is_public(self):
        r = self.client.get(f'/api/properties/{self.prop.id}/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['id'], self.prop.id)
        self.assertEqual(r.data['images'], [])

    def test_detail_unknown_id_returns_404(self):
        r = self.client.get('/api/properties/99999/')
        self.assertEqual(r.status_code, 404)
        self.assertIn('error', r.data)


class PropertyOwnershipTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user('owner', 'owner')
        self.other = make_user('other', 'owner')
        self.prop = make_property(self.owner)

    def test_update_by_owner(self):
        self.client.force_authenticate(self.owner)
        r = self.client.put(f'/api/properties/update/{self.prop.id}/', {'title': 'New'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.prop.refresh_from_db()
        self.assertEqual(self.prop.title, 'New')

    def test_patch_also_supported(self):
        self.client.force_authenticate(self.owner)
        r = self.client.patch(f'/api/properties/update/{self.prop.id}/', {'title': 'Patched'}, format='json')
        self.assertEqual(r.status_code, 200)

    def test_update_by_non_owner_forbidden_and_db_unchanged(self):
        self.client.force_authenticate(self.other)
        r = self.client.put(f'/api/properties/update/{self.prop.id}/', {'title': 'hacked'}, format='json')
        self.assertEqual(r.status_code, 403)
        self.prop.refresh_from_db()
        self.assertNotEqual(self.prop.title, 'hacked')

    def test_update_cannot_change_owner(self):
        self.client.force_authenticate(self.owner)
        self.client.put(f'/api/properties/update/{self.prop.id}/', {'owner': self.other.id}, format='json')
        self.prop.refresh_from_db()
        self.assertEqual(self.prop.owner, self.owner)

    def test_update_without_token_returns_401(self):
        r = self.client.put(f'/api/properties/update/{self.prop.id}/', {'title': 'x'}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_update_missing_property_returns_404(self):
        self.client.force_authenticate(self.owner)
        r = self.client.put('/api/properties/update/99999/', {'title': 'x'}, format='json')
        self.assertEqual(r.status_code, 404)

    def test_update_validation_error_returns_400(self):
        self.client.force_authenticate(self.owner)
        r = self.client.put(f'/api/properties/update/{self.prop.id}/', {'price': '-1'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_delete_non_owner_forbidden_then_owner_ok(self):
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.delete(f'/api/properties/delete/{self.prop.id}/').status_code, 403)
        self.assertTrue(Property.objects.filter(id=self.prop.id).exists())
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.delete(f'/api/properties/delete/{self.prop.id}/').status_code, 200)
        self.assertFalse(Property.objects.filter(id=self.prop.id).exists())

    def test_delete_missing_property_returns_404(self):
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.delete('/api/properties/delete/99999/').status_code, 404)

    def test_delete_cascades_to_inquiries(self):
        Inquiry.objects.create(property=self.prop, customer_name='x', customer_phone='9876543210', message='hi')
        self.client.force_authenticate(self.owner)
        self.client.delete(f'/api/properties/delete/{self.prop.id}/')
        self.assertFalse(Inquiry.objects.exists())

    def test_mark_sold_only_by_owner(self):
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.put(f'/api/properties/sold/{self.prop.id}/').status_code, 403)
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.put(f'/api/properties/sold/{self.prop.id}/').status_code, 200)
        self.prop.refresh_from_db()
        self.assertEqual(self.prop.status, 'sold')

    def test_mark_sold_removes_from_public_list(self):
        self.client.force_authenticate(self.owner)
        self.client.put(f'/api/properties/sold/{self.prop.id}/')
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(LIST).data['count'], 0)

    def test_mark_sold_missing_property_returns_404(self):
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.put('/api/properties/sold/99999/').status_code, 404)


class DashboardTests(BaseAPITestCase):
    def test_requires_auth(self):
        self.assertEqual(self.client.get('/api/properties/dashboard/').status_code, 401)

    def test_counts_only_own_data(self):
        owner, other = make_user('owner', 'owner'), make_user('other', 'owner')
        a = make_property(owner)
        make_property(owner, title='b', status='sold')
        theirs = make_property(other, title='c')
        Inquiry.objects.create(property=a, customer_name='x', customer_phone='9876543210', message='hi')
        Inquiry.objects.create(property=theirs, customer_name='y', customer_phone='9876543210', message='hi')

        self.client.force_authenticate(owner)
        r = self.client.get('/api/properties/dashboard/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data, {
            'total_properties': 2,
            'available_properties': 1,
            'sold_properties': 1,
            'total_inquiries': 1,
        })

    def test_empty_dashboard_is_all_zero(self):
        self.client.force_authenticate(make_user('new', 'owner'))
        r = self.client.get('/api/properties/dashboard/')
        self.assertEqual(r.data['total_properties'], 0)


class ImageTestBase(BaseAPITestCase):
    """Shared setUp (temp MEDIA_ROOT, owner, other, property) and upload() helper."""

    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        override = override_settings(MEDIA_ROOT=self.media)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(shutil.rmtree, self.media, True)

        self.owner = make_user('owner', 'owner')
        self.other = make_user('other', 'owner')
        self.prop = make_property(self.owner)

    def upload(self, data=None, name='a.png', content=None):
        content = content if content is not None else png_bytes()
        payload = {'property': self.prop.id, 'image': SimpleUploadedFile(name, content, 'image/png')}
        if data is not None:
            payload = data
        return self.client.post('/api/properties/upload-image/', payload, format='multipart')


class ImageUploadTests(ImageTestBase):
    def test_requires_auth(self):
        self.assertEqual(self.upload().status_code, 401)

    def test_owner_can_upload(self):
        self.client.force_authenticate(self.owner)
        r = self.upload()
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(self.prop.images.count(), 1)

    def test_uploaded_image_appears_in_property_detail(self):
        self.client.force_authenticate(self.owner)
        self.upload()
        r = self.client.get(f'/api/properties/{self.prop.id}/')
        self.assertEqual(len(r.data['images']), 1)

    def test_non_owner_cannot_upload_to_someone_elses_property(self):
        self.client.force_authenticate(self.other)
        r = self.upload()
        self.assertEqual(r.status_code, 403)
        self.assertEqual(PropertyImage.objects.count(), 0)

    def test_unknown_property_returns_400(self):
        self.client.force_authenticate(self.owner)
        r = self.upload({'property': 99999, 'image': SimpleUploadedFile('a.png', png_bytes(), 'image/png')})
        self.assertEqual(r.status_code, 400)

    def test_missing_image_returns_400(self):
        self.client.force_authenticate(self.owner)
        r = self.upload({'property': self.prop.id})
        self.assertEqual(r.status_code, 400)
        self.assertIn('image', r.data)

    def test_non_image_file_rejected(self):
        self.client.force_authenticate(self.owner)
        r = self.upload(content=b'this is not an image', name='evil.png')
        self.assertEqual(r.status_code, 400)

    def test_oversized_image_rejected(self):
        self.client.force_authenticate(self.owner)
        r = self.upload(content=png_bytes(extra_padding=5 * 1024 * 1024 + 1))
        self.assertEqual(r.status_code, 400)
        self.assertIn('image', r.data)

    def test_image_limit_per_property(self):
        for i in range(10):
            PropertyImage.objects.create(property=self.prop, image=f'property_images/{i}.png')
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.upload().status_code, 400)


def image_bytes(fmt='PNG', size=(4, 4)):
    buf = io.BytesIO()
    Image.new('RGB', size, 'blue').save(buf, fmt)
    return buf.getvalue()


class ImageHardeningTests(ImageTestBase):
    """Extra upload security checks, always as the property owner."""

    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.owner)

    def test_gif_extension_rejected(self):
        r = self.upload(name='a.gif', content=image_bytes('GIF'))
        self.assertEqual(r.status_code, 400)
        self.assertIn('image', r.data)

    def test_gif_renamed_to_png_rejected(self):
        r = self.upload(name='a.png', content=image_bytes('GIF'))
        self.assertEqual(r.status_code, 400)

    def test_script_file_rejected(self):
        r = self.upload(name='shell.php', content=b'<?php system($_GET["c"]); ?>')
        self.assertEqual(r.status_code, 400)

    def test_valid_png_with_dangerous_extension_rejected(self):
        """A real image saved as shell.php / .html / .svg must not be stored under that name."""
        for name in ('shell.php', 'page.html', 'vector.svg', 'run.exe'):
            with self.subTest(name=name):
                r = self.upload(name=name, content=image_bytes('PNG'))
                self.assertEqual(r.status_code, 400)
                self.assertIn('image', r.data)
        self.assertEqual(PropertyImage.objects.count(), 0)

    def test_extension_whitelist_is_stricter_than_django_default(self):
        """Django itself accepts .jfif / .tif for real images; we only allow jpg, jpeg, png, webp."""
        r = self.upload(name='photo.jfif', content=image_bytes('JPEG'))
        self.assertEqual(r.status_code, 400)
        self.assertIn('image', r.data)

    def test_jpeg_and_webp_allowed(self):
        self.assertEqual(self.upload(name='a.jpg', content=image_bytes('JPEG')).status_code, 201)
        self.assertEqual(self.upload(name='b.webp', content=image_bytes('WEBP')).status_code, 201)

    def test_huge_dimensions_rejected(self):
        r = self.upload(content=image_bytes('PNG', size=(8001, 1)))
        self.assertEqual(r.status_code, 400)
        self.assertIn('image', r.data)

    def test_stored_filename_is_random_not_client_controlled(self):
        import re
        r = self.upload(name='../../../etc/evil.png')
        self.assertEqual(r.status_code, 201, r.data)
        stored = PropertyImage.objects.get().image.name
        self.assertRegex(stored, r'^property_images/[0-9a-f]{32}\.png$')
        self.assertNotIn('evil', stored)

    def test_same_filename_twice_does_not_collide(self):
        self.upload(name='photo.png')
        self.upload(name='photo.png')
        names = list(PropertyImage.objects.values_list('image', flat=True))
        self.assertEqual(len(set(names)), 2)

    def test_upload_is_rate_limited(self):
        from unittest.mock import patch
        from core.throttles import UploadThrottle
        with patch.dict(UploadThrottle.THROTTLE_RATES, {'upload': '1/min'}):
            codes = [self.upload().status_code for _ in range(2)]
        self.assertEqual(codes, [201, 429])
