"""Paquete de configuración de Essenz Events.

CLAVE: importar la app de Celery aquí garantiza que se cargue
cuando Django arranca, de modo que @shared_task la encuentre.
"""
from .celery import app as celery_app

__all__ = ("celery_app",)
