"""URL configuration for the FlatDekhao project."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from core import health

urlpatterns = [
    path('health/live/', health.liveness, name='health-live'),
    path('health/ready/', health.readiness, name='health-ready'),
    path('metrics', health.metrics, name='metrics'),
    path(settings.ADMIN_URL, admin.site.urls),
    path('api/accounts/', include('accounts.urls')),
    path('api/properties/', include('properties.urls')),
    path('api/inquiries/', include('inquiries.urls')),
    path('api/favorites/', include('favorites.urls')),
]

if settings.DEBUG:
    # Interactive API docs and media serving are development-only.
    from drf_yasg import openapi
    from drf_yasg.views import get_schema_view
    from rest_framework import permissions

    schema_view = get_schema_view(
        openapi.Info(title='FlatDekhao API', default_version='v1'),
        public=True,
        permission_classes=(permissions.AllowAny,),
    )
    urlpatterns += [
        path('swagger/', schema_view.with_ui('swagger', cache_timeout=0), name='swagger'),
    ]

    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
