<img src=".github/banner.png" alt="Essenz Events: recibe los eventos y los procesa en segundo plano" width="100%">

# Essenz Events

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-092E20?style=flat-square&logo=django&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-37814A?style=flat-square&logo=celery&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?style=flat-square&logo=redis&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)

Centro unificado de eventos del ecosistema Essenz (Nivel 1 — Fundación, Proyecto 3).
Todos los microservicios publican aquí sus eventos de dominio; el procesamiento es
**asíncrono** (Celery + Redis) y el enrutamiento por tipo de evento decide el destino.

> 📚 **Documentación completa en [docs/](docs/README.md)**: arquitectura, referencia de la API,
> enrutamiento de eventos y guía de operaciones.

## Arquitectura

```
Productor (essenz-auth, …)
        │  POST /api/v1/events/
        ▼
┌─────────────────┐   1. valida y persiste   ┌────────────┐
│  Django + DRF   │ ───────────────────────► │ PostgreSQL │
│  (web :8002)    │                          └────────────┘
└────────┬────────┘
         │ 2. encola process_event(event_id)
         ▼
   ┌───────────┐        ┌──────────────────┐
   │   Redis   │ ─────► │  Celery worker    │ 3. route_event()
   │  (broker) │        │  (handlers.py)    │ ──► webhook a Notifications (Nivel 2)
   └───────────┘        └──────────────────┘
```

Regla de oro: **la API nunca procesa el evento**. Valida, persiste, responde
`202 Accepted` y delega al worker. La tabla `Event` es la fuente de verdad
(estados: `RECEIVED → PROCESSING → PROCESSED | FAILED`).

## Stack

- Django 5.2 + Django REST Framework 3.16
- Celery 5.5 con Redis 7 como broker y result backend
- PostgreSQL 16 (registro y auditoría de eventos)
- drf-spectacular (Swagger / OpenAPI 3)
- Docker + Docker Compose

## Levantar el entorno

```bash
cp .env.example .env   # ya existe un .env de desarrollo listo para usar
docker compose up --build
```

Servicios (puertos elegidos para convivir con auth :8000 y notifications :8001):

| Servicio | Contenedor            | Puerto host |
|----------|-----------------------|-------------|
| API      | essenz_events_web     | 8002        |
| Worker   | essenz_events_worker  | —           |
| Redis    | essenz_events_redis   | 6380        |
| Postgres | essenz_events_db      | 5433        |

- Swagger UI: http://localhost:8002/api/docs/
- Redoc:      http://localhost:8002/api/redoc/
- Health:     http://localhost:8002/health/  (verifica DB y broker)
- Admin:      http://localhost:8002/admin/  (`docker compose exec web python manage.py createsuperuser`)

> Nota: el worker de Celery **no recarga código automáticamente**. Tras editar
> `tasks.py` o `handlers.py`: `docker compose restart worker`.

## Publicar un evento

```bash
curl -X POST http://localhost:8002/api/v1/events/ \
  -H "Content-Type: application/json" \
  -d '{
        "event_type": "user.registered",
        "source": "essenz-auth",
        "payload": {"user_id": 42, "email": "nuevo@essenz.com"}
      }'
```

Respuesta `202 Accepted` con el `id` del evento. Consultar su estado:

```bash
curl http://localhost:8002/api/v1/events/<id>/
```

## Añadir un nuevo tipo de evento

1. Escribe un handler en [apps/events/handlers.py](apps/events/handlers.py):
   `def handle_order_paid(event): ...`
2. Regístralo en `HANDLERS` (tipo exacto) o `DOMAIN_HANDLERS` (todo un dominio).
3. `docker compose restart worker`.

Los tipos sin handler **no fallan**: quedan persistidos y auditables
(fallback `handle_unknown`).

## Estructura

```
essenz-events/
├── config/
│   ├── __init__.py        # carga la app de Celery al arrancar Django
│   ├── celery.py          # inicialización de Celery
│   ├── urls.py
│   └── settings/          # base / development / production
├── apps/
│   ├── core/              # healthcheck (DB + broker)
│   └── events/
│       ├── models.py      # Event: registro canónico y auditoría
│       ├── serializers.py # contrato de ingesta y representación
│       ├── views.py       # POST ingesta (202) + GET detalle
│       ├── tasks.py       # process_event: ciclo de vida + reintentos
│       └── handlers.py    # enrutamiento por tipo de evento
├── Dockerfile
├── docker-compose.yml     # web + worker + redis + db
└── requirements.txt
```

## Roadmap (Nivel 2)

- Autenticación servicio-a-servicio (JWT de essenz-auth o API keys) en la ingesta.
- Activar el webhook real hacia Essenz Notifications en `handle_user_registered`.
- Dead-letter: reproceso manual de eventos `FAILED` desde el admin.

## El ecosistema Essenz

| Repositorio | Qué hace |
| --- | --- |
| [essenz-master-orchestrator](https://github.com/RSNxru/essenz-master-orchestrator) | Gateway y Docker Compose que levantan los tres servicios |
| [essenz-auth](https://github.com/RSNxru/essenz-auth) | Usuarios, roles y tokens JWT |
| [essenz-notifications](https://github.com/RSNxru/essenz-notifications) | Envío por Email, Telegram, Discord y WhatsApp |
| **essenz-events** (este repositorio) | Registro y procesamiento asíncrono de eventos |
| [essenz-securescan](https://github.com/RSNxru/essenz-securescan) | Escáner de dependencias vulnerables |
| [essenz-portal](https://github.com/RSNxru/essenz-portal) | Landing y acceso a los proyectos |

---

Hecho por [Jesús Ríos Valdivia](https://github.com/RSNxru). Más proyectos en [nxru.me](https://www.nxru.me).
