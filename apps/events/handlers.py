"""Enrutamiento de eventos por tipo.

Aquí vive la lógica de negocio del hub: dado un evento, decidir qué
hacer con él. Las tareas (tasks.py) solo gestionan el ciclo de vida.

Para añadir un nuevo comportamiento:
  1. Escribe una función handler(event) -> None.
  2. Regístrala en HANDLERS con su event_type exacto, o como handler
     de dominio usando el prefijo "user.*", "order.*", etc.
"""
import logging

from django.conf import settings

logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# Handlers concretos
# ------------------------------------------------------------------
def handle_user_registered(event):
    """Un usuario nuevo se registró en essenz-auth.

    FUTURO (Nivel 2): reenviar a Essenz Notifications por webhook para
    disparar el email de bienvenida. El esqueleto quedaría así:

        import requests
        requests.post(
            settings.ESSENZ_NOTIFICATIONS_WEBHOOK_URL,
            json={
                "event_id": str(event.id),
                "event_type": event.event_type,
                "source": event.source,
                "payload": event.payload,
            },
            timeout=5,  # nunca bloquear el worker indefinidamente
        ).raise_for_status()
        # Si Notifications responde 5xx, raise_for_status() lanza una
        # excepción y Celery reintenta con backoff (ver tasks.py).
    """
    logger.info(
        "[user.registered] Usuario %s registrado. "
        "(Webhook a Essenz Notifications pendiente de Nivel 2: %s)",
        event.payload.get("user_id", "?"),
        settings.ESSENZ_NOTIFICATIONS_WEBHOOK_URL or "URL no configurada",
    )


def handle_user_domain(event):
    """Handler genérico para el resto del dominio user.* ."""
    logger.info("[%s] Evento de dominio usuario registrado en bitácora.", event.event_type)


def handle_unknown(event):
    """Fallback: el evento se persiste y queda auditable aunque nadie lo consuma.

    No lanzamos excepción: un tipo desconocido no es un error del hub,
    es un evento que todavía no tiene consumidores.
    """
    logger.warning(
        "[%s] Sin handler registrado (origen: %s). El evento queda almacenado.",
        event.event_type, event.source,
    )


# ------------------------------------------------------------------
# Tabla de enrutamiento
# ------------------------------------------------------------------
# Coincidencia exacta por event_type
HANDLERS = {
    "user.registered": handle_user_registered,
    # "user.password_reset": handle_user_password_reset,
    # "order.paid":          handle_order_paid,           (futuro essenz-billing)
    # "stock.low":           handle_stock_low,            (futuro inventario)
}

# Coincidencia por dominio (prefijo antes del primer punto)
DOMAIN_HANDLERS = {
    "user": handle_user_domain,
}


def route_event(event):
    """Resuelve y ejecuta el handler adecuado para un evento.

    Orden de resolución:
      1. Handler exacto por event_type   ("user.registered")
      2. Handler por dominio             ("user.*")
      3. Fallback handle_unknown
    """
    handler = HANDLERS.get(event.event_type)

    if handler is None:
        domain = event.event_type.split(".", 1)[0]
        handler = DOMAIN_HANDLERS.get(domain, handle_unknown)

    logger.debug("Enrutando %s -> %s", event.event_type, handler.__name__)
    handler(event)
