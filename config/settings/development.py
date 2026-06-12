"""Configuración de desarrollo: permisiva y con debug activo."""
from .base import *  # noqa: F401,F403

DEBUG = True

ALLOWED_HOSTS = ["*"]

# En dev permitimos cualquier origen para agilizar pruebas de frontend
CORS_ALLOW_ALL_ORIGINS = True
