"""API de ingesta y consulta de eventos.

REGLA DE ORO del hub: el endpoint de ingesta NUNCA procesa el evento.
Solo valida, persiste y delega a Celery. Responder rápido (202) es lo
que permite que todos los servicios publiquen sin acoplarse a nuestro
tiempo de procesamiento.
"""
import logging

from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import status
from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Event
from .serializers import EventDetailSerializer, EventIngestSerializer
from .tasks import process_event

logger = logging.getLogger(__name__)


class EventIngestView(APIView):
    """Recibe un evento de cualquier microservicio y lo encola para procesar."""

    # TODO Nivel 2: sustituir por autenticación servicio-a-servicio
    # (JWT emitido por essenz-auth o API key por servicio productor).
    permission_classes = [AllowAny]

    @extend_schema(
        summary="Ingestar un evento",
        description=(
            "Recibe un evento de dominio, lo persiste y delega su procesamiento "
            "a un worker de Celery. Responde **202 Accepted** de inmediato: el "
            "procesamiento es asíncrono. Consulta el estado en "
            "`GET /api/v1/events/{id}/`."
        ),
        request=EventIngestSerializer,
        responses={202: EventDetailSerializer},
        examples=[
            OpenApiExample(
                "Usuario registrado",
                value={
                    "event_type": "user.registered",
                    "source": "essenz-auth",
                    "payload": {"user_id": 42, "email": "nuevo@essenz.com"},
                },
                request_only=True,
            ),
        ],
        tags=["Eventos"],
    )
    def post(self, request):
        serializer = EventIngestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # 1. Persistir: el evento queda registrado aunque el broker esté caído
        event = serializer.save()

        # 2. Delegar a Celery: pasamos solo el id (los payloads grandes
        #    no viajan por el broker; el worker los lee de la DB)
        process_event.delay(str(event.id))

        logger.info("Evento %s (%s) encolado desde %s",
                    event.id, event.event_type, event.source)

        return Response(
            EventDetailSerializer(event).data,
            status=status.HTTP_202_ACCEPTED,
        )


class EventDetailView(RetrieveAPIView):
    """Consulta el estado de un evento por su UUID (¿ya se procesó?, ¿falló?)."""

    # TODO Nivel 2: misma autenticación servicio-a-servicio que la ingesta
    permission_classes = [AllowAny]
    queryset = Event.objects.all()
    serializer_class = EventDetailSerializer

    @extend_schema(
        summary="Consultar un evento",
        tags=["Eventos"],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)
