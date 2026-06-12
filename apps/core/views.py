"""Healthcheck del servicio: confirma Django, base de datos y broker."""
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from config.celery import app as celery_app


class HealthCheckView(APIView):
    """Estado del servicio y sus dependencias (DB y broker Redis)."""

    permission_classes = [AllowAny]
    throttle_classes = []  # los orquestadores hacen ping constante

    @extend_schema(
        summary="Healthcheck",
        description="Verifica conectividad con PostgreSQL y con el broker Redis.",
        responses={200: dict, 503: dict},
        tags=["Infraestructura"],
    )
    def get(self, request):
        checks = {"database": False, "broker": False}

        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            checks["database"] = True
        except Exception:
            pass

        try:
            celery_app.connection().ensure_connection(max_retries=1, timeout=2)
            checks["broker"] = True
        except Exception:
            pass

        healthy = all(checks.values())
        return Response(
            {"status": "ok" if healthy else "degraded", "checks": checks},
            status=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        )
