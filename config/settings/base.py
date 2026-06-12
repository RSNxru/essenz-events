"""
Essenz Events — Configuración base.

Todo lo común entre entornos vive aquí. Los entornos concretos
(development.py, production.py) importan de este módulo y solo
sobrescriben lo que cambia.
"""
from pathlib import Path

import environ

# ------------------------------------------------------------------
# Rutas y entorno
# ------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
)
# Lee .env si existe (en Docker las variables llegan vía env_file)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost"])

# ------------------------------------------------------------------
# Aplicaciones
# ------------------------------------------------------------------
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "drf_spectacular",
    "corsheaders",
]

LOCAL_APPS = [
    "apps.core",
    "apps.events",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# ------------------------------------------------------------------
# Middleware
# ------------------------------------------------------------------
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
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

# ------------------------------------------------------------------
# Base de datos — PostgreSQL (registro persistente de eventos)
# ------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", default="essenz_events"),
        "USER": env("POSTGRES_USER", default="essenz"),
        "PASSWORD": env("POSTGRES_PASSWORD", default=""),
        "HOST": env("POSTGRES_HOST", default="db"),
        "PORT": env("POSTGRES_PORT", default="5432"),
        "CONN_MAX_AGE": 60,
    }
}

# ------------------------------------------------------------------
# Django REST Framework
# ------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": (
        # Seguro por defecto: cada vista pública debe declararlo explícitamente
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_CLASSES": (
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ),
    "DEFAULT_THROTTLE_RATES": {
        # El hub recibe tráfico máquina-a-máquina: límite alto para anon en dev.
        # En Nivel 2 esto se sustituye por autenticación servicio-a-servicio
        # (JWT emitido por essenz-auth o API keys por servicio).
        "anon": "600/min",
        "user": "1000/min",
    },
}

# ------------------------------------------------------------------
# Celery — Redis como broker y backend de resultados
# ------------------------------------------------------------------
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://redis:6379/0")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default="redis://redis:6379/1")

# Solo JSON: los eventos son payloads JSON, nada de pickle (seguridad)
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]

CELERY_TIMEZONE = "UTC"
CELERY_ENABLE_UTC = True

# Fiabilidad: el ack se hace al TERMINAR la tarea; si el worker muere
# a mitad de un evento, otro worker lo retoma (requiere tareas idempotentes).
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1

# Evita tareas colgadas indefinidamente
CELERY_TASK_TIME_LIMIT = 60          # hard limit (segundos)
CELERY_TASK_SOFT_TIME_LIMIT = 45     # lanza SoftTimeLimitExceeded antes

# Los resultados expiran: el estado canónico vive en el modelo Event, no en Redis
CELERY_RESULT_EXPIRES = 3600

# ------------------------------------------------------------------
# Integraciones con otros servicios Essenz
# ------------------------------------------------------------------
# URL del webhook de Essenz Notifications (se consumirá en Nivel 2)
ESSENZ_NOTIFICATIONS_WEBHOOK_URL = env(
    "ESSENZ_NOTIFICATIONS_WEBHOOK_URL", default=""
)

# ------------------------------------------------------------------
# Swagger / OpenAPI — drf-spectacular
# ------------------------------------------------------------------
SPECTACULAR_SETTINGS = {
    "TITLE": "Essenz Events API",
    "DESCRIPTION": (
        "Centro unificado de eventos del ecosistema Essenz. "
        "Todos los microservicios publican aquí sus eventos de dominio; "
        "el procesamiento es asíncrono (Celery + Redis) y el enrutamiento "
        "por tipo de evento decide el destino (webhooks, notificaciones, etc.)."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": "/api/v1",
    "SWAGGER_UI_SETTINGS": {
        "persistAuthorization": True,
        "displayOperationId": False,
    },
}

# ------------------------------------------------------------------
# CORS
# ------------------------------------------------------------------
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])

# ------------------------------------------------------------------
# Internacionalización
# ------------------------------------------------------------------
LANGUAGE_CODE = "es"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# ------------------------------------------------------------------
# Archivos estáticos
# ------------------------------------------------------------------
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ------------------------------------------------------------------
# Logging básico hacia stdout (Docker-friendly)
# ------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "[{asctime}] {levelname} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
}
