"""Business metrics exposed at /metrics next to the automatic HTTP / DB metrics."""

from prometheus_client import Counter

USER_REGISTRATIONS = Counter(
    'flatdekhao_user_registrations_total', 'Accounts created', ['role']
)
PROPERTIES_CREATED = Counter(
    'flatdekhao_properties_created_total', 'Property listings created'
)
PROPERTIES_SOLD = Counter(
    'flatdekhao_properties_sold_total', 'Properties marked as sold'
)
INQUIRIES_CREATED = Counter(
    'flatdekhao_inquiries_created_total', 'Customer inquiries submitted'
)
IMAGE_UPLOADS = Counter(
    'flatdekhao_image_uploads_total', 'Property images uploaded'
)
LOGIN_FAILURES = Counter(
    'flatdekhao_login_failures_total', 'Rejected login attempts'
)
