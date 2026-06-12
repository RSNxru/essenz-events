"""Tareas Celery del hub de eventos.

La tarea es deliberadamente delgada: gestiona ciclo de vida (estados,
reintentos, errores) y delega la lógica de negocio a handlers.py.
"""
import logging

from celery import shared_task
from django.utils import timezone

from .handlers import route_event
from .models import Event

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="events.process_event",
    # Reintentos automáticos con backoff exponencial + jitter:
    # útil cuando el destino (ej. webhook de Notifications) está caído
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_jitter=True,
    max_retries=5,
)
def process_event(self, event_id: str):
    """Procesa un evento previamente persistido por la API.

    Recibe el UUID (no el payload completo): el broker solo transporta
    referencias; la fuente de verdad es la base de datos.
    """
    try:
        event = Event.objects.get(pk=event_id)
    except Event.DoesNotExist:
        # No tiene sentido reintentar un evento que no existe
        logger.error("Evento %s no encontrado; se descarta la tarea.", event_id)
        return

    event.status = Event.Status.PROCESSING
    event.save(update_fields=["status"])

    try:
        route_event(event)
    except Exception as exc:
        event.status = Event.Status.FAILED
        event.error_message = f"{type(exc).__name__}: {exc}"
        event.save(update_fields=["status", "error_message"])
        logger.warning(
            "Evento %s falló (intento %s/%s): %s",
            event.id, self.request.retries + 1, self.max_retries, exc,
        )
        # Re-lanzar dispara el autoretry; si se agotan los intentos,
        # el evento queda en FAILED con su error_message para auditoría
        raise

    event.status = Event.Status.PROCESSED
    event.processed_at = timezone.now()
    event.error_message = ""
    event.save(update_fields=["status", "processed_at", "error_message"])
    logger.info("Evento %s (%s) procesado correctamente.", event.id, event.event_type)
