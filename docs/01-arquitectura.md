# 01 · Arquitectura

## Qué es Essenz Events

Essenz Events es el **sistema nervioso central** del ecosistema Essenz: el único lugar al que todos los servicios cuentan *lo que acaba de pasar*. Cuando essenz-auth registra un usuario, cuando un futuro servicio de facturación cobra una orden, cuando el inventario detecta stock bajo — todos publican aquí un evento de dominio y siguen con su vida. Essenz Events lo persiste, lo procesa en segundo plano y decide a dónde enrutarlo.

Esto desacopla a los servicios entre sí: essenz-auth no necesita saber que existe essenz-notifications, ni cuántos consumidores le interesará mañana el evento `user.registered`. Solo publica. Los consumidores se conectan (o desconectan) sin tocar al productor.

Su principio rector, heredado de essenz-notifications, es que **la API nunca procesa el evento**. Valida, persiste, responde `202 Accepted` en milisegundos y delega el trabajo real a un *worker* de Celery.

## Stack tecnológico

| Componente | Tecnología | Rol |
|---|---|---|
| Framework web | Django 5.2 | ORM, admin, migraciones, seguridad base |
| API REST | Django REST Framework 3.16 | Serialización, validación, documentación |
| Tareas asíncronas | Celery 5.5 | Worker que procesa los eventos en segundo plano |
| Message broker | Redis 7 | Cola de tareas y backend de resultados de Celery |
| Base de datos | PostgreSQL 16 | Registro canónico y auditoría de todos los eventos |
| Documentación | drf-spectacular | OpenAPI 3 generado desde el código (Swagger) |
| Contenedores | Docker + Docker Compose | Entorno reproducible: web + worker + redis + db |

## Diagrama de arquitectura

![Arquitectura](img/arquitectura.svg)

Cuatro contenedores en una red interna de Docker:

- **`essenz_events_web`** — la API Django (puerto **8002** en el host, para convivir con auth en 8000 y notifications en 8001). En desarrollo corre `runserver` con el código montado como volumen: cualquier cambio en un `.py` recarga solo.
- **`essenz_events_worker`** — el worker de Celery. **Usa exactamente la misma imagen que web**; solo cambia el comando (`celery -A config worker`). Comparte el volumen de código, pero Celery no tiene autoreload: tras editar tareas o handlers, `docker compose restart worker`.
- **`essenz_events_redis`** — el broker (puerto **6380** en el host, el 6379 lo usa el redis de notifications). Por aquí solo viaja el **UUID** del evento, nunca el payload.
- **`essenz_events_db`** — PostgreSQL 16 (puerto **5433** en el host, el 5432 lo usa el postgres de auth). La tabla `Event` es la fuente de verdad.

Los *healthchecks* de Redis y PostgreSQL impiden que web y worker arranquen antes de tiempo. Los datos persisten en volúmenes (`essenz_events_pgdata`, `essenz_events_redisdata`): **apagar los contenedores no borra nada**.

## El viaje de un evento

![Flujo de un evento](img/flujo-evento.svg)

1. Un productor hace `POST /api/v1/events/` con `event_type`, `source` y `payload`.
2. La API valida el contrato, **guarda la fila con estado `RECEIVED`** y encola `process_event(uuid)`. Responde `202 Accepted` de inmediato — total: milisegundos.
3. El worker toma la tarea de Redis, **lee el evento completo de la base de datos** (por el broker solo viajó el UUID) y lo marca `PROCESSING`.
4. `route_event()` resuelve el handler adecuado según el tipo (ver [03 · Enrutamiento](03-enrutamiento.md)) y lo ejecuta.
5. Si sale bien → `PROCESSED` con fecha. Si el handler lanza una excepción → `FAILED` con el error registrado, y **Celery reintenta hasta 5 veces con backoff exponencial y jitter** (útil cuando el destino — por ejemplo el webhook de Notifications — está caído temporalmente).
6. El productor puede consultar el estado en cualquier momento: `GET /api/v1/events/{uuid}/`.

## Modelo de datos

Una sola tabla, deliberadamente simple — un hub de eventos vive o muere por su auditoría:

| Campo | Tipo | Notas |
|---|---|---|
| `id` | UUID (PK) | Público: los productores lo referencian sin exponer PKs secuenciales |
| `event_type` | char, indexado | Convención `"<dominio>.<acción>"`: `user.registered`, `order.paid` |
| `source` | char, indexado | Servicio emisor: `essenz-auth`, `essenz-billing`… |
| `payload` | JSONB | Datos del evento tal como los envió el productor |
| `status` | choices | `RECEIVED → PROCESSING → PROCESSED \| FAILED` |
| `error_message` | text | Diagnóstico cuando `status = FAILED` |
| `received_at` / `processed_at` | datetime | Trazabilidad temporal completa |

Índice compuesto `(event_type, status)` para la consulta operativa típica: «¿qué eventos de tal tipo fallaron?».

## Decisiones de diseño

- **Por el broker viaja el UUID, no el payload.** Redis es efímero y los payloads pueden crecer; la base de datos es la fuente de verdad. Si Redis se vacía, los eventos siguen registrados y son reprocesables.
- **Persistir antes de encolar.** Si el broker estuviera caído en el momento del POST, el evento ya quedó guardado; perderlo es imposible.
- **`acks_late = True` + `prefetch = 1`.** El worker confirma la tarea *al terminarla*: si muere a mitad de un evento, otro worker lo retoma. Exige handlers idempotentes — y por eso los handlers de bitácora lo son.
- **Un tipo desconocido no es un error.** El fallback `handle_unknown` registra y termina en `PROCESSED`: un evento sin consumidores *todavía* sigue siendo un evento válido y auditable.
- **Eventos inmutables en el admin.** El panel de administración es una consola de auditoría de solo lectura: los eventos nacen por API, nunca a mano.
- **Misma convención que el resto del Nivel 1**: `config/` + `apps/`, settings divididos (`base` / `development` / `production`), APIs versionadas bajo `/api/v1/`, español como idioma del proyecto.

## Estructura del proyecto

```
essenz-events/
├── config/                      # El "proyecto" Django
│   ├── __init__.py              # Expone celery_app al arrancar Django (clave para @shared_task)
│   ├── celery.py                # Instancia de Celery + autodiscover de tareas
│   ├── settings/
│   │   ├── base.py              # Común: DRF, Celery, DB, Swagger, integraciones
│   │   ├── development.py       # DEBUG, CORS abierto
│   │   └── production.py        # Endurecido: HTTPS, HSTS, cookies seguras
│   └── urls.py / wsgi.py / asgi.py
├── apps/
│   ├── core/                    # Healthcheck (verifica DB y broker)
│   └── events/                  # El dominio del hub
│       ├── models.py            # Event: registro canónico
│       ├── serializers.py       # Contrato de ingesta + representación de salida
│       ├── views.py             # POST ingesta (202) + GET detalle
│       ├── tasks.py             # process_event: ciclo de vida + reintentos
│       ├── handlers.py          # Enrutamiento por tipo de evento
│       └── admin.py             # Consola de auditoría (solo lectura)
├── Dockerfile                   # python:3.12-slim, usuario no-root
├── docker-compose.yml           # web + worker + redis + db
└── requirements.txt             # Versiones fijadas
```

## Qué viene después (Nivel 2)

- **Autenticación servicio-a-servicio** en la ingesta: hoy es `AllowAny` (con `TODO` explícito en el código); pasará a JWT emitido por essenz-auth o API keys por servicio productor.
- **Webhook real hacia essenz-notifications**: el esqueleto ya está comentado en `handle_user_registered`, con la URL configurable por entorno (`ESSENZ_NOTIFICATIONS_WEBHOOK_URL`).
- **Dead-letter / reproceso**: acción de admin para reencolar eventos `FAILED` tras corregir la causa.
