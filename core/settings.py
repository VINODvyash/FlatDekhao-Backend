"""
Django settings for the FlatDekhao project.

Secrets and environment-specific values come from environment variables
(or a local .env file, which is git-ignored). See .env.example.
"""

import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv is optional
    pass


def env_bool(name, default):
    return os.environ.get(name, str(default)).strip().lower() in ('1', 'true', 'yes', 'on')


def env_list(name, default=''):
    return [item.strip() for item in os.environ.get(name, default).split(',') if item.strip()]


BASE_DIR = Path(__file__).resolve().parent.parent


# --------------------------------------------------------------------------
# Core security settings
# FIX W8: secrets / DEBUG / ALLOWED_HOSTS were hard-coded in source control.
# --------------------------------------------------------------------------
DEBUG = env_bool('DEBUG', True)  # set DEBUG=False in production

SECRET_KEY = os.environ.get('SECRET_KEY')
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = 'dev-only-insecure-key-do-not-use-in-production'  # nosec B105  # noqa: S105
    else:
        raise ImproperlyConfigured('SECRET_KEY environment variable is required when DEBUG=False.')

ALLOWED_HOSTS = env_list('ALLOWED_HOSTS', 'localhost,127.0.0.1')
CSRF_TRUSTED_ORIGINS = env_list('CSRF_TRUSTED_ORIGINS')

# FIX S3: the admin lives at a predictable URL by default; make it configurable
# so bots scanning /admin/ do not find it (set ADMIN_URL=my-secret-panel/).
ADMIN_URL = os.environ.get('ADMIN_URL', 'admin/').lstrip('/')


INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    'rest_framework',
    'rest_framework_simplejwt',
    # FIX S1: lets us revoke refresh tokens (logout, rotation, password change)
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'drf_yasg',
    'django_prometheus',

    'accounts',
    'properties',
    'inquiries',
    'favorites',
]

MIDDLEWARE = [
    'django_prometheus.middleware.PrometheusBeforeMiddleware',
    'core.observability.RequestIDMiddleware',
    # FIX W8: corsheaders was installed but its middleware was never added,
    # so browsers on another origin (React/Vue frontend) were blocked.
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'core.observability.AccessLogMiddleware',
    'django_prometheus.middleware.PrometheusAfterMiddleware',
]

if not DEBUG:
    # static files in production (runserver serves them itself in development)
    MIDDLEWARE.insert(2, 'whitenoise.middleware.WhiteNoiseMiddleware')

CORS_ALLOWED_ORIGINS = env_list(
    'CORS_ALLOWED_ORIGINS',
    'http://localhost:3000,http://localhost:5173',
)

ROOT_URLCONF = 'core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'core.wsgi.application'


# SQLite by default; PostgreSQL when DB_NAME is set (psycopg2 is in requirements).
if os.environ.get('DB_NAME'):
    DATABASES = {
        'default': {
            'ENGINE': 'django_prometheus.db.backends.postgresql',
            'NAME': os.environ['DB_NAME'],
            'USER': os.environ.get('DB_USER', ''),
            'PASSWORD': os.environ.get('DB_PASSWORD', ''),
            'HOST': os.environ.get('DB_HOST', 'localhost'),
            'PORT': os.environ.get('DB_PORT', '5432'),
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django_prometheus.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }


AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    # FIX S4: minimum length raised from Django's default of 8 to 10.
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 10},
    },
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTH_USER_MODEL = 'accounts.User'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# FIX S5: cap request sizes so a single request cannot exhaust memory.
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024      # 10 MB (non-file body)
FILE_UPLOAD_MAX_MEMORY_SIZE = 6 * 1024 * 1024       # larger files stream to disk
DATA_UPLOAD_MAX_NUMBER_FIELDS = 200

if not DEBUG:
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
    }


# Cache
# FIX O1: the default cache is per-process memory. With several gunicorn workers each
# worker kept its own rate-limit counters, so a limit of 60/hour was really 60 x workers.
# Set REDIS_URL so every worker (and every container) shares one counter.
REDIS_URL = os.environ.get('REDIS_URL', '')
if REDIS_URL:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': REDIS_URL,
        }
    }
else:
    CACHES = {'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}}


# --------------------------------------------------------------------------
# Django REST framework
# --------------------------------------------------------------------------
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    'DEFAULT_PAGINATION_CLASS': 'core.pagination.StandardPagination',
    'PAGE_SIZE': 10,

    # FIX S6: in production only JSON is served; the browsable API (HTML forms,
    # extra attack surface and information disclosure) is development-only.
    'DEFAULT_RENDERER_CLASSES': (
        ['rest_framework.renderers.JSONRenderer']
        + (['rest_framework.renderers.BrowsableAPIRenderer'] if DEBUG else [])
    ),

    # FIX W10 / S7: global limits plus tighter per-endpoint limits (per client IP).
    'DEFAULT_THROTTLE_CLASSES': (
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ),
    'DEFAULT_THROTTLE_RATES': {
        'anon': os.environ.get('THROTTLE_ANON', '1000/hour'),
        'user': os.environ.get('THROTTLE_USER', '5000/hour'),
        'register': os.environ.get('THROTTLE_REGISTER', '20/hour'),
        'login': os.environ.get('THROTTLE_LOGIN', '60/hour'),
        'inquiry': os.environ.get('THROTTLE_INQUIRY', '30/hour'),
        'upload': os.environ.get('THROTTLE_UPLOAD', '60/hour'),
        'password': os.environ.get('THROTTLE_PASSWORD', '10/hour'),
    },
}

# FIX W8: access tokens lived 7 days. A stolen token was valid for a week.
# FIX S1: refresh tokens rotate on every use and the old one is blacklisted,
# so a stolen refresh token stops working as soon as the real user refreshes.
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=int(os.environ.get('JWT_ACCESS_MINUTES', '30'))),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=int(os.environ.get('JWT_REFRESH_DAYS', '7'))),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'UPDATE_LAST_LOGIN': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
}


# --------------------------------------------------------------------------
# Browser / transport hardening
# --------------------------------------------------------------------------
# Always on
X_FRAME_OPTIONS = 'DENY'
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'same-origin'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'

# FIX S2: only when DEBUG=False (HTTPS in production, plain HTTP on localhost).
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_SSL_REDIRECT = env_bool('SECURE_SSL_REDIRECT', True)
    # Probes and the Prometheus scraper talk to the container over plain HTTP.
    SECURE_REDIRECT_EXEMPT = [r'^health/', r'^metrics$']
    SECURE_HSTS_SECONDS = int(os.environ.get('SECURE_HSTS_SECONDS', str(60 * 60 * 24 * 365)))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool('SECURE_HSTS_INCLUDE_SUBDOMAINS', False)
    SECURE_HSTS_PRELOAD = False
    # Set BEHIND_PROXY=True when running behind nginx / a load balancer that
    # terminates TLS and sends X-Forwarded-Proto.
    if env_bool('BEHIND_PROXY', False):
        SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# HSTS includeSubDomains and preload are deliberate opt-ins: preload is very hard to undo and
# includeSubDomains breaks any subdomain that is not HTTPS. Turn them on via env when you are sure.
SILENCED_SYSTEM_CHECKS = ['security.W005', 'security.W021']


# --------------------------------------------------------------------------
# Observability: logging, metrics, error tracking
# --------------------------------------------------------------------------
# /metrics is closed in production unless METRICS_TOKEN is set (then Bearer auth).
METRICS_TOKEN = os.environ.get('METRICS_TOKEN', '')

LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO').upper()
LOG_FORMAT = os.environ.get('LOG_FORMAT', 'text' if DEBUG else 'json')  # json | text

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'filters': {'request_id': {'()': 'core.observability.RequestIDFilter'}},
    'formatters': {
        'json': {'()': 'core.observability.JSONFormatter'},
        'text': {'format': '%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s'},
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'filters': ['request_id'],
            'formatter': 'json' if LOG_FORMAT == 'json' else 'text',
        },
    },
    'root': {'handlers': ['console'], 'level': LOG_LEVEL},
    'loggers': {
        'django.request': {'handlers': ['console'], 'level': 'WARNING', 'propagate': False},
        'django.security': {'handlers': ['console'], 'level': 'WARNING', 'propagate': False},
        'flatdekhao.access': {'handlers': ['console'], 'level': 'INFO', 'propagate': False},
    },
}

# Error tracking (optional): set SENTRY_DSN to enable. No personal data is sent.
SENTRY_DSN = os.environ.get('SENTRY_DSN', '')
if SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        integrations=[DjangoIntegration()],
        environment=os.environ.get('SENTRY_ENVIRONMENT', 'production' if not DEBUG else 'development'),
        release=os.environ.get('RELEASE', ''),
        traces_sample_rate=float(os.environ.get('SENTRY_TRACES_SAMPLE_RATE', '0.1')),
        send_default_pii=False,
    )
