# 04 · Operaciones

## Levantar el entorno

```bash
cp .env.example .env       # primera vez; los defaults de desarrollo funcionan tal cual
docker compose up -d --build
```

Cuatro contenedores, con puertos elegidos para convivir con el resto del Nivel 1:

| Servicio | Contenedor | Puerto host | Notas |
|---|---|---|---|
| API | `essenz_events_web` | **8002** | auth usa 8000, notifications 8001 |
| Worker | `essenz_events_worker` | — | misma imagen que web |
| Redis | `essenz_events_redis` | **6380** | el 6379 lo usa el redis de notifications |
| PostgreSQL | `essenz_events_db` | **5433** | el 5432 lo usa el postgres de auth |

El servicio `web` ejecuta `migrate` automáticamente al arrancar. Los healthchecks de `db` y `redis` retienen a `web` y `worker` hasta que ambos respondan.

Verificación rápida de que todo vive:

```bash
curl http://localhost:8002/health/
# → {"status": "ok", "checks": {"database": true, "broker": true}}
```

## Comandos del día a día

```bash
docker compose ps                          # estado de los 4 contenedores
docker compose logs -f worker              # ver el procesamiento de eventos en vivo
docker compose logs -f web                 # logs de la API
docker compose restart worker              # OBLIGATORIO tras editar tasks.py/handlers.py
docker compose exec web python manage.py makemigrations events
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser   # para entrar a /admin/
docker compose exec db psql -U essenz essenz_events        # consola SQL directa
docker compose exec redis redis-cli                        # inspeccionar el broker
docker compose down                        # apagar (los volúmenes persisten)
docker compose down -v                     # apagar Y BORRAR datos (cuidado)
```

> **El detalle que siempre se olvida:** el worker de Celery **no recarga código automáticamente**. El `runserver` de web sí. Si editaste un handler y «no pasa nada», es esto: `docker compose restart worker`.

## Variables de entorno

Definidas en `.env` (copiar de `.env.example`; `.env` está en `.gitignore` y nunca se versiona):

| Variable | Default dev | Qué controla |
|---|---|---|
| `DJANGO_SECRET_KEY` | (cambiar en prod) | Firma criptográfica de Django |
| `DJANGO_DEBUG` | `True` | Nunca `True` en producción |
| `DJANGO_SETTINGS_MODULE` | `config.settings.development` | Qué settings cargar |
| `POSTGRES_*` | `essenz_events` / `essenz` / … | Conexión a la base de datos |
| `CELERY_BROKER_URL` | `redis://redis:6379/0` | Cola de tareas (`redis` = nombre del servicio compose) |
| `CELERY_RESULT_BACKEND` | `redis://redis:6379/1` | Resultados de tareas (DB 1 para no mezclar) |
| `ESSENZ_NOTIFICATIONS_WEBHOOK_URL` | `http://host.docker.internal:8001/...` | Destino del webhook (Nivel 2) |
| `CORS_ALLOWED_ORIGINS` | localhost:3000/5173 | Frontends permitidos |

## Probar el flujo completo a mano

```bash
# 1. Publicar
curl -X POST http://localhost:8002/api/v1/events/ \
  -H "Content-Type: application/json" \
  -d '{"event_type": "user.registered", "source": "essenz-auth", "payload": {"user_id": 1}}'

# 2. Mirar el worker (otra terminal): debe aparecer "procesado correctamente"
docker compose logs -f worker

# 3. Consultar con el id devuelto en el paso 1
curl http://localhost:8002/api/v1/events/<id>/
# → "status": "PROCESSED"
```

## Solución de problemas

| Síntoma | Causa probable | Remedio |
|---|---|---|
| Eventos eternos en `RECEIVED` | El worker no corre o no ve Redis | `docker compose ps`, luego `docker compose logs worker` |
| Edité un handler y se ignora | Celery no recarga código | `docker compose restart worker` |
| `FAILED` con error de red | El destino del handler está caído | Nada que hacer: el retry con backoff lo entrega cuando vuelva; revisar `error_message` si agotó intentos |
| `/health/` devuelve `degraded` | DB o Redis caídos | El propio JSON dice cuál: `checks.database` / `checks.broker` |
| Puerto ocupado al levantar | Otro servicio Essenz usa 8002/6380/5433 | `docker ps` para ver quién; los puertos de cada servicio están en la tabla de arriba |
| `relation "events_event" does not exist` | Migraciones sin aplicar | `docker compose exec web python manage.py migrate` |

## Auditoría desde el admin

`http://localhost:8002/admin/` (crear superusuario primero). El modelo Event es **solo lectura a propósito**: filtros por estado, origen y tipo; búsqueda por UUID. Es la consola para responder «¿qué pasó con el evento X?» sin abrir psql.
