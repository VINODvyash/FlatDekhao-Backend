from unittest.mock import patch

from core.testing import BaseAPITestCase, make_property, make_user
from core.throttles import InquiryThrottle

from .models import Inquiry

CREATE = '/api/inquiries/create/'


def inquiry_payload(prop, **overrides):
    data = {
        'property': prop.id,
        'customer_name': 'Asha',
        'customer_phone': '9876543210',
        'message': 'Is it still available?',
    }
    data.update(overrides)
    return data


class CreateInquiryTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user('owner', 'owner')
        self.prop = make_property(self.owner)

    def test_anonymous_user_can_create_inquiry(self):
        r = self.client.post(CREATE, inquiry_payload(self.prop), format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Inquiry.objects.get().property, self.prop)

    def test_unknown_property_returns_400(self):
        r = self.client.post(CREATE, {**inquiry_payload(self.prop), 'property': 99999}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('property', r.data)

    def test_sold_property_cannot_receive_inquiries(self):
        sold = make_property(self.owner, title='sold', status='sold')
        r = self.client.post(CREATE, inquiry_payload(sold), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Inquiry.objects.exists())

    def test_missing_fields_return_400(self):
        for field in ('customer_name', 'customer_phone', 'message', 'property'):
            with self.subTest(missing=field):
                data = inquiry_payload(self.prop)
                del data[field]
                r = self.client.post(CREATE, data, format='json')
                self.assertEqual(r.status_code, 400)
                self.assertIn(field, r.data)

    def test_invalid_phone_rejected(self):
        for bad in ('abc', '1', '<script>'):
            with self.subTest(phone=bad):
                r = self.client.post(CREATE, inquiry_payload(self.prop, customer_phone=bad), format='json')
                self.assertEqual(r.status_code, 400)

    def test_invalid_email_rejected(self):
        r = self.client.post(CREATE, inquiry_payload(self.prop, customer_email='nope'), format='json')
        self.assertEqual(r.status_code, 400)

    def test_message_length_limit(self):
        r = self.client.post(CREATE, inquiry_payload(self.prop, message='x' * 2001), format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('message', r.data)

    def test_inquiry_creation_is_rate_limited(self):
        with patch.dict(InquiryThrottle.THROTTLE_RATES, {'inquiry': '2/min'}):
            codes = [
                self.client.post(CREATE, inquiry_payload(self.prop), format='json').status_code
                for _ in range(3)
            ]
        self.assertEqual(codes, [201, 201, 429])


class ReadInquiryTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.owner = make_user('owner', 'owner')
        self.other = make_user('other', 'owner')
        self.admin = make_user('boss', 'admin')
        mine = make_property(self.owner, title='mine')
        theirs = make_property(self.other, title='theirs')
        Inquiry.objects.create(property=mine, customer_name='for-owner', customer_phone='9876543210', message='m')
        Inquiry.objects.create(property=theirs, customer_name='for-other', customer_phone='9876543210', message='m')

    def names(self, url):
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        return [i['customer_name'] for i in r.data['results']]

    def test_inquiry_list_is_not_public(self):
        """Regression: GET /api/inquiries/ used to leak all customer phone numbers."""
        self.assertEqual(self.client.get('/api/inquiries/').status_code, 401)

    def test_my_inquiries_requires_auth(self):
        self.assertEqual(self.client.get('/api/inquiries/my/').status_code, 401)

    def test_owner_sees_only_inquiries_on_own_properties(self):
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.names('/api/inquiries/my/'), ['for-owner'])
        self.assertEqual(self.names('/api/inquiries/'), ['for-owner'])

    def test_user_without_properties_sees_nothing(self):
        self.client.force_authenticate(make_user('tenant'))
        self.assertEqual(self.names('/api/inquiries/'), [])

    def test_admin_sees_all_inquiries(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(sorted(self.names('/api/inquiries/')), ['for-other', 'for-owner'])
