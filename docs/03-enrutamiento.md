# 03 · Enrutamiento de eventos

El enrutamiento es la lógica de negocio del hub y vive completa en [`apps/events/handlers.py`](../apps/events/handlers.py). Las tareas ([`tasks.py`](../apps/events/tasks.py)) solo gestionan el ciclo de vida — estados, reintentos, errores — y delegan aquí la pregunta importante: **dado este evento, ¿qué hago con él?**

## Resolución en tres niveles

`route_event(event)` busca un handler en este orden y ejecuta el primero que encuentra:

```
1. HANDLERS["user.registered"]      ← coincidencia exacta por event_type
2. DOMAIN_HANDLERS["user"]          ← coincidencia por dominio (prefijo antes del punto)
3. handle_unknown                   ← fallback universal
```

Esta jerarquía permite empezar grueso y refinar después: hoy todo `order.*` puede ir a un handler de dominio que solo registra en bitácora; mañana `order.paid` recibe su handler exacto sin tocar nada más.

## El fallback no falla — y eso es deliberado

Un tipo de evento sin handler **no es un error del hub**: es un evento que todavía no tiene consumidores. `handle_unknown` deja una advertencia en el log y termina normal — el evento queda `PROCESSED` y almacenado. El día que aparezca su consumidor, los eventos históricos ya están en la tabla.

Esto significa que **los productores nunca se rompen por publicar un tipo nuevo**: pueden empezar a emitir `billing.invoice_created` meses antes de que exista quien lo escuche.

## Cómo añadir un handler nuevo

Tres pasos, un solo archivo:

```python
# 1. Escribe la función (firma: recibe el Event, no devuelve nada)
def handle_order_paid(event):
    amount = event.payload.get("amount")
    ...

# 2. Regístrala en la tabla de enrutamiento
HANDLERS = {
    "user.registered": handle_user_registered,
    "order.paid": handle_order_paid,        # ← nueva línea
}

# 3. Reinicia el worker (Celery no recarga código solo)
#    docker compose restart worker
```

Reglas de la casa para handlers:

- **Idempotentes.** Con `acks_late` un evento puede procesarse dos veces si un worker muere a media tarea. Un handler que «registra en bitácora» es naturalmente idempotente; uno que «cobra una tarjeta» debe verificar antes de actuar.
- **Lanzar excepción = pedir reintento.** Si el handler falla con una excepción, Celery reintenta con backoff exponencial hasta 5 veces y después deja el evento en `FAILED` con el error guardado. No hace falta capturar nada: dejar subir la excepción *es* el mecanismo.
- **Timeouts siempre.** Un handler que llama a la red debe poner `timeout=` — el worker tiene un límite duro de 60s por tarea, pero no hay que llegar a él.

## El caso estrella: webhook a essenz-notifications (Nivel 2)

`handle_user_registered` ya contiene el esqueleto comentado de la primera integración real del ecosistema: cuando essenz-auth publique `user.registered`, este hub lo reenviará por webhook a essenz-notifications para disparar el email de bienvenida.

```python
import requests
requests.post(
    settings.ESSENZ_NOTIFICATIONS_WEBHOOK_URL,   # configurable por .env
    json={
        "event_id": str(event.id),
        "event_type": event.event_type,
        "source": event.source,
        "payload": event.payload,
    },
    timeout=5,                                    # nunca bloquear el worker
).raise_for_status()
```

La gracia del diseño: si Notifications está caído, `raise_for_status()` lanza, Celery reintenta con backoff y el evento termina entregándose solo cuando el destino vuelva — sin que essenz-auth se entere jamás de que hubo un problema.

La URL ya viaja por entorno (`ESSENZ_NOTIFICATIONS_WEBHOOK_URL` en `.env`), así que activar la integración será descomentar el bloque y reiniciar el worker.

## Dominios previstos del ecosistema

| Dominio | Productor | Ejemplos de eventos |
|---|---|---|
| `user.*` | essenz-auth | `user.registered`, `user.password_reset` |
| `order.*` | essenz-billing (futuro) | `order.paid`, `order.payment_failed` |
| `stock.*` | inventario (futuro) | `stock.low`, `stock.replenished` |
| `notification.*` | essenz-notifications | `notification.sent`, `notification.failed` |
