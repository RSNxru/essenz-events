# 02 · Referencia de la API

Toda la API está autodocumentada con Swagger en [`/api/docs/`](http://localhost:8002/api/docs/) (y Redoc en `/api/redoc/`). Esta página es el resumen de campaña.

## El contrato del evento

Todo productor del ecosistema debe enviar exactamente esto:

| Campo | Tipo | Obligatorio | Reglas |
|---|---|---|---|
| `event_type` | string | sí | Formato `"<dominio>.<acción>"` en minúsculas: `user.registered`, `order.payment_failed`. Validado con regex. |
| `source` | string | sí | Nombre del servicio emisor: `essenz-auth`, `essenz-billing`… |
| `payload` | objeto JSON | no (default `{}`) | Datos libres del evento. Debe ser un objeto, no una lista ni un escalar. |

La convención `dominio.acción` no es decorativa: el enrutador la usa para resolver handlers por dominio (`user.*`) cuando no hay handler exacto. Ver [03 · Enrutamiento](03-enrutamiento.md).

## `POST /api/v1/events/` — Ingestar un evento

Recibe el evento, lo persiste y lo encola. **Nunca lo procesa en línea**: responde `202 Accepted` en milisegundos.

```bash
curl -X POST http://localhost:8002/api/v1/events/ \
  -H "Content-Type: application/json" \
  -d '{
        "event_type": "user.registered",
        "source": "essenz-auth",
        "payload": {"user_id": 42, "email": "nuevo@essenz.com"}
      }'
```

Respuesta `202 Accepted`:

```json
{
  "id": "639c506c-29af-4e29-a790-3bbceed87dab",
  "event_type": "user.registered",
  "source": "essenz-auth",
  "payload": {"user_id": 42, "email": "nuevo@essenz.com"},
  "status": "RECEIVED",
  "error_message": "",
  "received_at": "2026-06-12T16:58:25.063260Z",
  "processed_at": null
}
```

El `id` es el recibo del productor: con él puede consultar el estado más tarde.

Errores de validación → `400 Bad Request` con el detalle por campo:

```json
{"event_type": ["Formato inválido. Usa \"<dominio>.<acción>\" en minúsculas, ej. \"user.registered\"."]}
```

> **Autenticación:** en el Nivel 1 el endpoint es abierto (`AllowAny`) porque el hub vive en la red interna de Docker. El `TODO` de Nivel 2 es autenticación servicio-a-servicio con los JWT de essenz-auth.

## `GET /api/v1/events/{uuid}/` — Consultar un evento

Devuelve el estado actual: ¿ya se procesó?, ¿falló?, ¿por qué?

```bash
curl http://localhost:8002/api/v1/events/639c506c-29af-4e29-a790-3bbceed87dab/
```

```json
{
  "id": "639c506c-29af-4e29-a790-3bbceed87dab",
  "event_type": "user.registered",
  "source": "essenz-auth",
  "payload": {"user_id": 42, "email": "nuevo@essenz.com"},
  "status": "PROCESSED",
  "error_message": "",
  "received_at": "2026-06-12T16:58:25.063260Z",
  "processed_at": "2026-06-12T16:58:25.134326Z"
}
```

## `GET /health/` — Healthcheck

Pensado para orquestadores y balanceadores. Verifica las dos dependencias reales:

```json
{"status": "ok", "checks": {"database": true, "broker": true}}
```

Si alguna falla devuelve `503` con `"status": "degraded"` — así un orquestador sabe que debe esperar o alertar.

## Ciclo de vida del estado

```
RECEIVED ──worker toma la tarea──► PROCESSING ──handler OK──► PROCESSED
                                       │
                                       └──excepción──► FAILED ──retry (hasta 5)──► PROCESSING …
```

- `RECEIVED` — persistido y encolado; el worker aún no lo toma.
- `PROCESSING` — un worker lo está procesando ahora mismo.
- `PROCESSED` — terminado; `processed_at` registra cuándo.
- `FAILED` — el handler lanzó una excepción; `error_message` guarda `TipoDeError: detalle`. Celery reintenta con backoff exponencial (1s, 2s, 4s… máx. 300s, 5 intentos). Si todos fallan, queda en `FAILED` para auditoría y futuro reproceso.

## La tarea Celery: `events.process_event`

No es un endpoint, pero es la otra mitad del contrato. Firma: `process_event(event_id: str)`.

| Configuración | Valor | Por qué |
|---|---|---|
| `autoretry_for` | `Exception` | Cualquier fallo del handler reintenta solo |
| `retry_backoff` / `retry_jitter` | exponencial + jitter | No martillear a un destino caído |
| `max_retries` | 5 | Después queda `FAILED` auditable |
| `acks_late` | `True` | Si el worker muere a media tarea, otro la retoma |
| `time_limit` / `soft_time_limit` | 60s / 45s | Ninguna tarea cuelga el worker indefinidamente |
