# Documentación de Essenz Events

Centro unificado de eventos del ecosistema Essenz — **Nivel 1 (Fundación), Proyecto 3**.

| Documento | Contenido |
|---|---|
| [01 · Arquitectura](01-arquitectura.md) | Qué es, stack, estructura del proyecto, modelo de datos y decisiones de diseño |
| [02 · Referencia de la API](02-api.md) | Endpoints REST con ejemplos, contrato del evento y ciclo de vida completo |
| [03 · Enrutamiento de eventos](03-enrutamiento.md) | Cómo se decide qué hacer con cada evento y cómo añadir handlers nuevos |
| [04 · Operaciones](04-operaciones.md) | Levantar el entorno, comandos del día a día, variables de entorno y solución de problemas |

## Vista rápida

- **URL base (desarrollo):** `http://localhost:8002` (8002 para convivir con auth en 8000 y notifications en 8001)
- **Documentación interactiva:** [/api/docs/](http://localhost:8002/api/docs/) (Swagger)
- **Healthcheck:** [/health/](http://localhost:8002/health/) — verifica PostgreSQL y Redis
- **Panel de administración:** [/admin/](http://localhost:8002/admin/)
- **Levantar todo:** `docker compose up -d --build` → 4 contenedores: API, worker, Redis y PostgreSQL
