# =============================================================
# Essenz Events — Dockerfile de desarrollo
# =============================================================
FROM python:3.12-slim

# Evita .pyc y fuerza salida de logs sin buffer
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Dependencias del sistema (cliente de postgres para healthchecks/psql)
RUN apt-get update \
    && apt-get install -y --no-install-recommends postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Instala dependencias primero para aprovechar la cache de capas
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copia el código fuente
COPY . .

# Usuario no-root (buena práctica incluso en dev)
RUN addgroup --system essenz && adduser --system --ingroup essenz essenz \
    && chown -R essenz:essenz /app
USER essenz

EXPOSE 8000

# El comando real lo define docker-compose (web: runserver / worker: celery)
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
