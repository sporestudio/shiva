"""Django settings for La planta de Shiva.

Every value that changes between environments comes from an environment
variable (see ``.env.example`` at the repository root). The defaults suit
local development against the services in ``docker-compose.yml``.
"""

from __future__ import annotations

from pathlib import Path

import django_stubs_ext
from celery.schedules import crontab

from config.env import env_bool, env_int, env_list, env_str, load_dotenv
from config.mail import smtp_options
from irc_client.network import read_networks

# Lets generic Django classes such as ``UserAdmin[User]`` be subscripted at
# runtime, as the type stubs require.
django_stubs_ext.monkeypatch()

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / ".env")

DEBUG = env_bool("DJANGO_DEBUG", default=False)
# Required outside development: a missing key must stop the server, not fall
# back to a known value.
SECRET_KEY = env_str("DJANGO_SECRET_KEY", "dev-only-insecure-key" if DEBUG else None)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", ["localhost", "127.0.0.1"] if DEBUG else [])

# Origin of the Next.js site. The API trusts it for CSRF, and allauth builds
# the links in its emails (verification, password reset) from it.
WEB_ORIGIN = env_str("WEB_ORIGIN", "http://localhost:3001")
CSRF_TRUSTED_ORIGINS = [WEB_ORIGIN]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "ninja",
    # Before allauth: its email templates replace the ones allauth brings.
    "accounts",
    "allauth",
    "allauth.account",
    "allauth.headless",
    "catalog",
    "ingest",
    "irc_client",
    "library",
]

MIDDLEWARE = [
    "config.health.health",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env_str("POSTGRES_DB", "shiva"),
        "USER": env_str("POSTGRES_USER", "shiva"),
        "PASSWORD": env_str("POSTGRES_PASSWORD", "shiva" if DEBUG else None),
        "HOST": env_str("POSTGRES_HOST", "localhost"),
        "PORT": env_int("POSTGRES_PORT", 5432),
        "CONN_MAX_AGE": 60,
        # How much of a misspelled search must appear in a title or author. At 0.5, "Austin" still finds Austen.
        "OPTIONS": {"options": "-c pg_trgm.word_similarity_threshold=0.5"},
    },
}

# Holds the counters of the rate limits. Without a shared cache each process
# counts on its own, which is only good enough for development.
CACHE_URL = env_str("CACHE_URL", "")
if CACHE_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": CACHE_URL}}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Accounts ----------------------------------------------------------------

# Set before the first migration: swapping the user model later is painful.
AUTH_USER_MODEL = "accounts.User"

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    # The account screen promises "At least 10 characters."
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# allauth runs headless: Next.js renders every screen and calls its JSON API.
HEADLESS_ONLY = True
HEADLESS_FRONTEND_URLS = {
    "account_confirm_email": f"{WEB_ORIGIN}/account/verify-email/{{key}}",
    # The form to ask for the link is part of the account screen.
    "account_reset_password": f"{WEB_ORIGIN}/account",
    "account_reset_password_from_key": f"{WEB_ORIGIN}/account/password/reset/{{key}}",
    "account_signup": f"{WEB_ORIGIN}/account",
}
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*"]
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_SIGNUP_FORM_CLASS = "accounts.forms.SignupForm"
ACCOUNT_EMAIL_SUBJECT_PREFIX = ""
ACCOUNT_USER_MODEL_USERNAME_FIELD = None

# allauth limits the attempts to sign in, join or reset a password by address,
# and the API limits the reports of problems. Without the number of proxies in
# front, every visitor shares the address of the proxy, and so the limit.
ALLAUTH_TRUSTED_PROXY_COUNT = NINJA_NUM_PROXIES = env_int("TRUSTED_PROXY_COUNT", 0)

SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG

# Django 6.1 replaces EMAIL_BACKEND and the EMAIL_* settings with MAILERS.
MAILERS = {
    "default": {"BACKEND": "django.core.mail.backends.smtp.EmailBackend", "OPTIONS": smtp_options(debug=DEBUG)},
}
DEFAULT_FROM_EMAIL = env_str("DEFAULT_FROM_EMAIL", "La planta de Shiva <noreply@localhost>" if DEBUG else None)

# Background tasks --------------------------------------------------------

CELERY_BROKER_URL = env_str("CELERY_BROKER_URL", "redis://localhost:6379/0")
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_WORKER_CONCURRENCY = env_int("CELERY_WORKER_CONCURRENCY", 2)
# With REMAP_SIGTERM=SIGQUIT, a deploy gives the tasks this time to finish, in
# seconds. The ones that do not go back to the queue, for another worker.
CELERY_WORKER_SOFT_SHUTDOWN_TIMEOUT = 20
CELERY_TIMEZONE = "UTC"
# Redis hands a task to another worker when nobody confirms it in this time:
# longer than the longest task.
CELERY_BROKER_TRANSPORT_OPTIONS = {"visibility_timeout": 8 * 60 * 60}
CELERY_BEAT_SCHEDULE = {
    # Before the ingest, which would spend the requests that VirusTotal allows in a day.
    "recheck-files": {"task": "ingest.tasks.recheck_files", "schedule": crontab(hour="1", minute="40")},
    "ingest-gutenberg": {"task": "ingest.tasks.ingest_gutenberg", "schedule": crontab(hour="4", minute="40")},
}

# Books copied every night. The first copy of a catalog takes many nights, so
# it neither floods the mirror nor fills the storage at once.
INGEST_FILES_PER_RUN = env_int("INGEST_FILES_PER_RUN", 400)
RECHECK_FILES_PER_RUN = env_int("RECHECK_FILES_PER_RUN", 100)
# The folder shared with the container that opens the files. Without it, they
# are opened in a process of this computer.
INSPECTOR_FOLDER = env_str("INSPECTOR_FOLDER", "")
# How the ingest introduces itself to other services, with an address to write to.
HTTP_CONTACT = env_str("HTTP_CONTACT", "")
USER_AGENT = f"shiva ({HTTP_CONTACT})" if HTTP_CONTACT else "shiva"
# Without a key, nobody is asked about the files.
VIRUSTOTAL_API_KEY = env_str("VIRUSTOTAL_API_KEY", "")

# IRC ---------------------------------------------------------------------

# One process keeps all the connections: ``manage.py run_irc``.
IRC_NETWORKS = read_networks()
# The functions that hear about every event, as (client, event).
IRC_HANDLERS = ["irc_client.handlers.log_event"]

# Logs --------------------------------------------------------------------

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "{asctime} {levelname} {message}", "style": "{"}},
    "handlers": {"stderr": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "loggers": {
        "irc_client": {"handlers": ["stderr"], "level": "INFO"},
        # At the debug level, the library writes the passwords it sends.
        "irc.client": {"level": "INFO"},
    },
}

# Internationalization ----------------------------------------------------

LANGUAGE_CODE = "en"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# Static files ------------------------------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
# Only the image of the container collects them, and serves the ones of the
# admin site itself. In development, runserver finds them.
if STATIC_ROOT.is_dir():
    MIDDLEWARE.insert(
        MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1,
        "whitenoise.middleware.WhiteNoiseMiddleware",
    )

# Book files --------------------------------------------------------------

# Never served by URL: downloads go through the API, which checks the rights
# for the visitor's country on every request.
MEDIA_ROOT = BASE_DIR / "media"

# Visitor's country --------------------------------------------------------

# Rights depend on the country. The proxy in front of the site states it in
# this header and must overwrite any value the visitor sends; a request
# without a valid one can download nothing.
COUNTRY_HEADER = env_str("COUNTRY_HEADER", "")
# For development only, when no header is configured. Elsewhere it is always
# empty, whatever the environment says: a missing header offers no download.
DEFAULT_COUNTRY = env_str("DEFAULT_COUNTRY", "ES") if DEBUG else ""
