"""Inicialización de Celery para Essenz Events.

El worker se levanta con:  celery -A config worker --loglevel=info
(así lo hace el servicio `worker` en docker-compose.yml).
"""
import os

from celery import Celery

# Mismo settings module que Django (en Docker llega vía .env)
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

app = Celery("essenz_events")

# Toda la configuración de Celery vive en settings.py bajo el prefijo CELERY_
app.config_from_object("django.conf:settings", namespace="CELERY")

# Descubre tasks.py dentro de cada app instalada (apps.events.tasks, etc.)
app.autodiscover_tasks()
