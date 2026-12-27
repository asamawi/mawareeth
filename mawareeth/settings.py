import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import dj_database_url
from decouple import Csv, config
from django.core.exceptions import ImproperlyConfigured

import i18n
from mawareeth.web_headers import add_web_headers

# Build paths inside the project like this: os.path.join(BASE_DIR, ...)
BASE_DIR = Path(__file__).resolve().parent.parent

# Application version (major.minor.patch). The publish workflow derives it and
# bakes it into the image; see "Release version numbers" in deploy/README.md.
def _dev_patch(base):
    """The patch after the highest v<base>.N release tag in this checkout's history, or 0
    when there is no git, no history, or no such tag (as in the image, which has no .git)."""
    try:
        tags = subprocess.run(
            ["git", "tag", "--merged", "HEAD", "--list", f"v{base}.*"],
            cwd=BASE_DIR, capture_output=True, text=True, timeout=5, check=True,
        ).stdout.split()
    except (OSError, subprocess.SubprocessError):
        return 0
    pattern = rf"v{re.escape(base)}\.(0|[1-9][0-9]*)"
    patches = [int(match.group(1)) for tag in tags if (match := re.fullmatch(pattern, tag))]
    return max(patches) + 1 if patches else 0


def _app_version():
    version = config("APP_VERSION", default="").strip()
    if version:
        return version
    try:
        base = (BASE_DIR / "VERSION").read_text(encoding="utf-8").strip()
    except OSError as error:
        raise ImproperlyConfigured("The VERSION file is required when APP_VERSION is not set.") from error
    if not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", base):
        raise ImproperlyConfigured("The VERSION file must contain major.minor.")
    return f"{base}.{_dev_patch(base)}-dev"


APP_VERSION = _app_version()
RELEASE_VERSION = config("RELEASE_VERSION", default=APP_VERSION)
RELEASE_COMMIT_SHA = config("RELEASE_COMMIT_SHA", default="local")
DJANGO_ENV = config("DJANGO_ENV", default="development").strip().lower()
VALID_DJANGO_ENVS = {"development", "test", "production"}
if DJANGO_ENV not in VALID_DJANGO_ENVS:
    allowed = ", ".join(sorted(VALID_DJANGO_ENVS))
    raise ImproperlyConfigured(f"DJANGO_ENV must be one of: {allowed}.")
IS_PRODUCTION = DJANGO_ENV == "production"
VALID_DATABASE_SSL_MODES = {"disable", "prefer", "require", "verify-ca", "verify-full"}
VERIFIED_DATABASE_SSL_MODES = {"verify-ca", "verify-full"}
# "disable" is for the private Compose PostgreSQL. Anything reached over a
# network must verify the server's certificate.
PRODUCTION_DATABASE_SSL_MODES = {"disable"} | VERIFIED_DATABASE_SSL_MODES


def _csv_setting(name, *, required=False):
    values = [item.strip() for item in config(name, default="", cast=Csv()) if item.strip()]
    if required and not values:
        raise ImproperlyConfigured(f"{name} must be set when DJANGO_ENV=production.")
    return values


def _production_hosts():
    hosts = _csv_setting("DJANGO_ALLOWED_HOSTS", required=IS_PRODUCTION)
    if IS_PRODUCTION:
        invalid = [host for host in hosts if host == "*" or "*" in host or "://" in host or "/" in host]
        if invalid:
            raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS must contain explicit hostnames only.")
    return hosts


def _csrf_trusted_origins():
    origins = _csv_setting("DJANGO_CSRF_TRUSTED_ORIGINS", required=IS_PRODUCTION)
    if IS_PRODUCTION:
        for origin in origins:
            parsed = urlparse(origin)
            if (
                parsed.scheme != "https"
                or not parsed.netloc
                or parsed.path not in ("", "/")
                or parsed.params
                or parsed.query
                or parsed.fragment
                or "*" in parsed.netloc
            ):
                raise ImproperlyConfigured(
                    "DJANGO_CSRF_TRUSTED_ORIGINS must contain explicit HTTPS origins only."
                )
    else:
        # `next dev` serves the pages on :3000 and proxies /api/ to Django, so its
        # POSTs carry that Origin. Without this the first anonymous write is rejected.
        origins = [*origins, "http://localhost:3000", "http://127.0.0.1:3000"]
    return origins


def _database_ssl_mode():
    default = "" if IS_PRODUCTION else "disable"
    mode = config("DATABASE_SSL_MODE", default=default).strip().lower()
    if not mode:
        raise ImproperlyConfigured("DATABASE_SSL_MODE must be set when DJANGO_ENV=production.")
    if mode not in VALID_DATABASE_SSL_MODES:
        allowed = ", ".join(sorted(VALID_DATABASE_SSL_MODES))
        raise ImproperlyConfigured(f"DATABASE_SSL_MODE must be one of: {allowed}.")
    if IS_PRODUCTION and mode not in PRODUCTION_DATABASE_SSL_MODES:
        # "prefer" silently falls back to plaintext and "require" never checks
        # the server's certificate; production must state either private
        # non-TLS ("disable") or a verified TLS mode.
        allowed = ", ".join(sorted(PRODUCTION_DATABASE_SSL_MODES))
        raise ImproperlyConfigured(
            f"DATABASE_SSL_MODE must be one of {allowed} when DJANGO_ENV=production."
        )
    return mode


def _database_ssl_root_cert(ssl_mode):
    root_cert = config("DATABASE_SSL_ROOT_CERT", default="").strip()
    if IS_PRODUCTION and ssl_mode in VERIFIED_DATABASE_SSL_MODES:
        if not root_cert:
            raise ImproperlyConfigured(
                f"DATABASE_SSL_ROOT_CERT must be set when DATABASE_SSL_MODE={ssl_mode}."
            )
        if not os.access(root_cert, os.R_OK) or not Path(root_cert).is_file():
            raise ImproperlyConfigured("DATABASE_SSL_ROOT_CERT must be the path of a readable CA file.")
    return root_cert


def _required_production_setting(name, default):
    value = config(name, default="").strip()
    if IS_PRODUCTION and not value:
        raise ImproperlyConfigured(f"{name} must be set when DJANGO_ENV=production.")
    return value or default


def _require_secret_key():
    default = "" if IS_PRODUCTION else "local-secret-key-for-testing"
    secret_key = config("DJANGO_KEY", default=default)
    if IS_PRODUCTION and not secret_key:
        raise ImproperlyConfigured("DJANGO_KEY must be set when DJANGO_ENV=production.")
    return secret_key


def _build_database_config():
    database_url = config("DATABASE_URL", default="")
    connect_timeout = config("DATABASE_CONNECT_TIMEOUT", default=5, cast=int)
    ssl_mode = _database_ssl_mode()
    ssl_root_cert = _database_ssl_root_cert(ssl_mode)

    if connect_timeout <= 0:
        raise ImproperlyConfigured("DATABASE_CONNECT_TIMEOUT must be a positive integer.")

    if IS_PRODUCTION and not database_url:
        raise ImproperlyConfigured("DATABASE_URL must be set when DJANGO_ENV=production.")

    if database_url:
        database = dj_database_url.parse(database_url, conn_max_age=600)
    else:
        database = {
            "ENGINE": config("ENGINE", default="django.db.backends.postgresql"),
            "NAME": config("DATABASE_NAME", default="mydb_mawareeth"),
            "HOST": config("DATABASE_HOST", default="localhost"),
            "USER": config("DB_USER", default="postgres"),
            "PASSWORD": config("DB_PASS", default="postgres"),
            "PORT": config("POSTGRES_PORT", default="5432"),
            "CONN_MAX_AGE": 600,
        }

    if "postgresql" in database.get("ENGINE", ""):
        database.setdefault("OPTIONS", {})
        database["OPTIONS"]["sslmode"] = ssl_mode
        if ssl_root_cert:
            database["OPTIONS"]["sslrootcert"] = ssl_root_cert
        database["OPTIONS"].setdefault("connect_timeout", connect_timeout)

    return {"default": database}


SECRET_KEY = _require_secret_key()
DEBUG = config("DJANGO_DEBUG", default=not IS_PRODUCTION, cast=bool)
if IS_PRODUCTION and DEBUG:
    raise ImproperlyConfigured("DEBUG must be False when DJANGO_ENV=production.")

PRESETS_ALLOW_UNCHECKED = config("PRESETS_ALLOW_UNCHECKED", default=False, cast=bool)
if IS_PRODUCTION and PRESETS_ALLOW_UNCHECKED:
    raise ImproperlyConfigured("PRESETS_ALLOW_UNCHECKED must be False when DJANGO_ENV=production.")

# The public calculation API and its free limit for each client IP address (public_api.admission).
PUBLIC_API_ENABLED = config("PUBLIC_API_ENABLED", default=True, cast=bool)
try:
    PUBLIC_API_FREE_PER_IP_PER_HOUR = config("PUBLIC_API_FREE_PER_IP_PER_HOUR", default=60, cast=int)
except ValueError as error:
    raise ImproperlyConfigured("PUBLIC_API_FREE_PER_IP_PER_HOUR must be an integer of at least 1.") from error
if PUBLIC_API_FREE_PER_IP_PER_HOUR < 1:
    raise ImproperlyConfigured("PUBLIC_API_FREE_PER_IP_PER_HOUR must be an integer of at least 1.")

# The monthly usage counts of API keys are kept this long (public_api.keys).
PUBLIC_API_USAGE_RETENTION_MONTHS = 24

# The longest a store call of a public request waits for a lock or a statement (metrics.admission.bounded).
PUBLIC_API_STORE_TIMEOUT_MS = 500

ALLOWED_HOSTS = _production_hosts()
CSRF_TRUSTED_ORIGINS = _csrf_trusted_origins()


# Application definition

INSTALLED_APPS = [
    'calc.apps.CalcConfig',
    'user_auth.apps.UserAuthConfig',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.sites',
    'django.contrib.humanize',
    'mawareeth',
    'polymorphic',
    'active_link',
    'social_django',
    'waffle',
    'rest_framework',
    'api.apps.ApiConfig',
    'reports.apps.ReportsConfig',
    'metrics.apps.MetricsConfig',
    'support.apps.SupportConfig',
    'public_api.apps.PublicApiConfig',
]

# Default primary key field type for models
# See: https://docs.djangoproject.com/en/stable/ref/settings/#default-auto-field
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

MIDDLEWARE = [
    # Must stay first: private health probes bypass host validation and the
    # HTTPS redirect applied by everything below it.
    'mawareeth.middleware.HealthCheckMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    # Outside the case lock, so each logged foundation latency includes lock waits.
    'mawareeth.middleware.FoundationOutcomeMiddleware',
    # Must stay directly before SessionMiddleware: it locks the visitor's session
    # row before the session is loaded and releases it after the session is saved,
    # so overlapping case writes run one after another.
    'mawareeth.middleware.CaseWriteLockMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',

    'django.middleware.locale.LocaleMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    # Between the two auth middlewares: the public API never reads the session.
    'public_api.middleware.SessionlessViewMiddleware',
    'django.contrib.auth.middleware.LoginRequiredMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'social_django.middleware.SocialAuthExceptionMiddleware',
    'waffle.middleware.WaffleMiddleware',
]

ROOT_URLCONF = 'mawareeth.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'django.template.context_processors.i18n',
                'social_django.context_processors.backends',
                'social_django.context_processors.login_redirect',
                'mawareeth.context_processors.app_version',
            ],
        },
    },
]

WSGI_APPLICATION = 'mawareeth.wsgi.application'

DATABASES = _build_database_config()
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

# Password validation
# https://docs.djangoproject.com/en/3.0/ref/settings/#auth-password-validators

# The default hasher is deliberately slow; tests create and log in many users, so
# `manage.py test` (and the workers it spawns, which inherit argv) use a fast one.
if sys.argv[1:2] == ["test"]:
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
# https://docs.djangoproject.com/en/3.0/topics/i18n/

LANGUAGE_CODE = config("LANGUAGE_CODE", default=i18n.default_locale())
USE_THOUSAND_SEPARATOR = True
TIME_ZONE = 'Asia/Riyadh'

USE_I18N = True

USE_TZ = True


# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/3.0/howto/static-files/

# Static files settings
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage" if not DEBUG else "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

# The Next.js export, built into the release image at web-dist/ and served from
# the site root (/<locale>/...). It is absent in development and tests, where
# /<locale>/ pages 404 while / and /app/... still redirect.
WEB_DIST_DIR = BASE_DIR / 'web-dist'
if WEB_DIST_DIR.is_dir():
    WHITENOISE_ROOT = WEB_DIST_DIR
WHITENOISE_INDEX_FILE = True
WHITENOISE_ADD_HEADERS_FUNCTION = add_web_headers

REPORT_STATUS_PROVIDER = None

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': ['rest_framework.authentication.SessionAuthentication'],
    'DEFAULT_PERMISSION_CLASSES': ['rest_framework.permissions.IsAuthenticated'],
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_PARSER_CLASSES': ['rest_framework.parsers.JSONParser'],
    'DEFAULT_THROTTLE_RATES': {'auth': '20/hour', 'case_write': '120/hour', 'case_preview': '300/hour', 'report_draft': '30/hour',
                                'share_invite': '30/hour',
                                'share_view': '300/hour', 'support_deletion': '20/hour'},
    # Caddy leaves X-Forwarded-For as "client, cloudflare" behind Cloudflare and replaces it
    # with the single client address otherwise, so the client is the 2nd entry from the end
    # (or the only one). Without this DRF keys on the whole header, which a client can vary.
    'NUM_PROXIES': 2,
}

# Anonymous interview cases live in the Django session and expire after this much idle time.
# Logged-in sessions keep Django's default (SESSION_COOKIE_AGE).
ANONYMOUS_CASE_IDLE_SECONDS = 24 * 60 * 60
# Switch only after every rollback-eligible image reads schema 2.
try:
    SNAPSHOT_WRITE_VERSION = config('SNAPSHOT_WRITE_VERSION', default=1, cast=int)
except ValueError as error:
    raise ImproperlyConfigured('SNAPSHOT_WRITE_VERSION must be 1 or 2.') from error
if SNAPSHOT_WRITE_VERSION not in (1, 2):
    raise ImproperlyConfigured('SNAPSHOT_WRITE_VERSION must be 1 or 2.')
# Off, a save refuses content a pre-Epic-14 image cannot read (the 8 newer relationship codes, a Country pin,
# answers). Turn on only after the rollback slot advertises the full content on /health/release/.
_write_extended = config('SNAPSHOT_WRITE_EXTENDED', default='0')
if _write_extended not in ('0', '1'):
    raise ImproperlyConfigured('SNAPSHOT_WRITE_EXTENDED must be 0 or 1.')
SNAPSHOT_WRITE_EXTENDED = _write_extended == '1'
# The longest a Case write waits for the session row lock before a retryable 503. AD-27 gives the
# Share preview a 1 s p95 on 4G: about 300 ms of that is the network round trip and about 200 ms
# the engine and presentation, which leaves 500 ms for any lock wait.
CASE_LOCK_TIMEOUT_MS = 500


SITE_ID = config("SITE_ID",default=1, cast=int)

LOCALE_PATHS = [
    (os.path.join(BASE_DIR, "locale")),
]

prefix_default_language = False

LANGUAGES = i18n.django_languages()
# Production sends through Brevo's SMTP relay; anywhere else prints to the console.
EMAIL_BACKEND = (
    "django.core.mail.backends.smtp.EmailBackend" if IS_PRODUCTION
    else "django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = "smtp-relay.brevo.com"
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = _required_production_setting('BREVO_SMTP_LOGIN', default='')
EMAIL_HOST_PASSWORD = _required_production_setting('BREVO_SMTP_KEY', default='')
# Mail is sent during the request, so a stalled relay must not hold a worker.
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = "noreply@mawareeth.com"
SERVER_EMAIL = "notifications@mawareeth.com"

# Support: every Ticket's Reply-To is t-<token>@SUPPORT_REPLY_DOMAIN, and Message-IDs use the same domain.
_HOSTNAME_RE = re.compile(r'^(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*$')
SUPPORT_REPLY_DOMAIN = _required_production_setting('SUPPORT_REPLY_DOMAIN', default='reply.localhost').lower()
# At most 200 characters, so t-<32 hex>@<domain> and the Message-ID fit their database columns.
if len(SUPPORT_REPLY_DOMAIN) > 200 or not _HOSTNAME_RE.fullmatch(SUPPORT_REPLY_DOMAIN):
    raise ImproperlyConfigured('SUPPORT_REPLY_DOMAIN must be a hostname of at most 200 characters.')
# Brevo inbound-parsing webhook path secrets: the current one and, while rotating, the previous one. Empty disables it.
_INBOUND_SECRET_RE = re.compile(r'^[A-Za-z0-9_-]{32,128}$')
def _inbound_secrets(raw):
    raw = raw.strip()
    if not raw:
        return ()
    entries = tuple(raw.split(','))
    if len(entries) > 2 or not all(_INBOUND_SECRET_RE.fullmatch(e.strip()) for e in entries):
        raise ImproperlyConfigured(
            'SUPPORT_INBOUND_SECRETS must be at most 2 comma-separated secrets of 32-128 characters [A-Za-z0-9_-].')
    return tuple(e.strip() for e in entries)


SUPPORT_INBOUND_SECRETS = _inbound_secrets(config('SUPPORT_INBOUND_SECRETS', default=''))
SUPPORT_CONTACT_PER_IP_PER_HOUR = 5
# Content-free email to staff for each new Ticket and stored visitor reply (a plain constant, no env lookup).
SUPPORT_STAFF_EMAIL = 'support@mawareeth.com'
SUPPORT_CONTACT_MIN_SECONDS = 3
SUPPORT_MESSAGE_MAX_CHARS = 5000
# Retention and deletion (Story 13.5). Documented in deploy/README.md, "Support data retention and deletion".
SUPPORT_CLOSED_TICKET_RETENTION_MONTHS = 12
SUPPORT_SENT_PAYLOAD_DAYS = 30
SUPPORT_CONTACT_WINDOW_HOURS = 2
# Longer than the oldest kept backup (Restic keeps 6 monthly), so a restore can always replay a deletion.
SUPPORT_DELETION_LEDGER_DAYS = 400
SUPPORT_DELETION_LINK_DAYS = 7

SECURE_SSL_REDIRECT = IS_PRODUCTION or config("SSL_REDIRECT", default=False, cast=bool)
SESSION_COOKIE_SECURE = IS_PRODUCTION or config("SESSION_COOKIE", default=False, cast=bool)
CSRF_COOKIE_SECURE = IS_PRODUCTION or config("CSRF_COOKIE", default=False, cast=bool)
SECURE_REFERRER_POLICY = 'same-origin'
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_HSTS_SECONDS = 31536000 if IS_PRODUCTION else config("SECURE_HSTS_SECONDS", default=0, cast=int)
SECURE_HSTS_INCLUDE_SUBDOMAINS = IS_PRODUCTION or config("SECURE_HSTS_INCLUDE_SUBDOMAINS", default=False, cast=bool)
SECURE_HSTS_PRELOAD = IS_PRODUCTION or config("SECURE_HSTS_PRELOAD", default=False, cast=bool)

AUTHENTICATION_BACKENDS = [
    'social_core.backends.linkedin.LinkedinOpenIdConnect',
    'social_core.backends.instagram.InstagramOAuth2',
    'social_core.backends.facebook.FacebookOAuth2',
    'django.contrib.auth.backends.ModelBackend',
]

LOGIN_URL = 'login'
# Without this, social-auth middleware returns None on errors, causing 500s.
SOCIAL_AUTH_LOGIN_ERROR_URL = '/accounts/login/?error=social'
# A literal path: social-auth accepts only values that start with '/'.
LOGIN_REDIRECT_URL = '/accounts/cases/'
LOGOUT_URL = 'logout'
LOGOUT_REDIRECT_URL = '/'

SOCIAL_AUTH_FACEBOOK_KEY = config("FACEBOOK_KEY",default=0,cast=int)
SOCIAL_AUTH_FACEBOOK_SECRET = config("FACEBOOK_SECRET",default=" ")
SOCIAL_AUTH_FACEBOOK_SCOPE = ['email']
SOCIAL_AUTH_FACEBOOK_PROFILE_EXTRA_PARAMS = {
  'fields': 'id, name, email, picture.type(large)'
}

SOCIAL_AUTH_FACEBOOK_EXTRA_DATA = [
    ('name', 'name'),
    ('email', 'email'),
    ('picture', 'picture'),
]

# LinkedIn retired the OAuth2 r_liteprofile/r_emailaddress scopes in 2023;
# "Sign In with LinkedIn using OpenID Connect" grants openid/profile/email,
# which is the backend's default scope.
SOCIAL_AUTH_LINKEDIN_OPENIDCONNECT_KEY = config("LINKEDIN_KEY",default=" ")
SOCIAL_AUTH_LINKEDIN_OPENIDCONNECT_SECRET = config("LINKEDIN_SECRET",default=" ")

SOCIAL_AUTH_PIPELINE = (
    'social_core.pipeline.social_auth.social_details',
    'social_core.pipeline.social_auth.social_uid',
    'social_core.pipeline.social_auth.auth_allowed',
    'social_core.pipeline.social_auth.social_user',
    'social_core.pipeline.user.get_username',
    'social_core.pipeline.social_auth.associate_by_email',
    'social_core.pipeline.user.create_user',
    'social_core.pipeline.social_auth.associate_user',
    'social_core.pipeline.social_auth.load_extra_data',
    'social_core.pipeline.user.user_details',
)
WAFFLE_CREATE_MISSING_FLAGS = True
WAFFLE_CREATE_MISSING_SWITCHES = True
WAFFLE_CREATE_MISSING_SAMPLES = True

# Django's own default logging only sends request-handling errors to the
# console when DEBUG=True, and ADMINS is unset here, so with DEBUG=False
# (always the case in production) unhandled-exception 500s were invisible
# in the container logs. Route them to stdout unconditionally -- Docker
# captures stdout/stderr regardless of DEBUG.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "redact_inbound_secret": {"()": "mawareeth.log_redaction.RedactInboundSecret"},
    },
    "formatters": {
        "verbose": {
            "format": "[{levelname}] {asctime} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
            "filters": ["redact_inbound_secret"],
        },
    },
    "loggers": {
        "mawareeth.metrics": {"level": "INFO"},
        "mawareeth.support": {"level": "INFO"},
        "mawareeth.public_api": {"level": "INFO"},
        "weasyprint": {"level": "WARNING"},
        "fontTools": {"level": "WARNING"},
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
        "django.security": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
}
