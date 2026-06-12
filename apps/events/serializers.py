"""Serializers de la API de eventos."""
import re

from rest_framework import serializers

from .models import Event

# "<dominio>.<acción>" en minúsculas: user.registered, order.payment_failed
EVENT_TYPE_PATTERN = re.compile(r"^[a-z0-9_]+(\.[a-z0-9_]+)+$")


class EventIngestSerializer(serializers.ModelSerializer):
    """Payload de entrada del endpoint de ingesta.

    Contrato mínimo que todo productor del ecosistema debe cumplir:
      - event_type : "<dominio>.<acción>"  (ej. "user.registered")
      - source     : nombre del servicio emisor (ej. "essenz-auth")
      - payload    : objeto JSON libre con los datos del evento
    """

    payload = serializers.JSONField(
        required=False, default=dict,
        help_text="Datos del evento (objeto JSON libre).",
    )

    class Meta:
        model = Event
        fields = ["event_type", "source", "payload"]

    def validate_event_type(self, value):
        if not EVENT_TYPE_PATTERN.match(value):
            raise serializers.ValidationError(
                'Formato inválido. Usa "<dominio>.<acción>" en minúsculas, '
                'ej. "user.registered".'
            )
        return value

    def validate_payload(self, value):
        if not isinstance(value, dict):
            raise serializers.ValidationError("El payload debe ser un objeto JSON.")
        return value


class EventDetailSerializer(serializers.ModelSerializer):
    """Representación de salida: lo que devolvemos al productor y en consultas."""

    class Meta:
        model = Event
        fields = [
            "id", "event_type", "source", "payload",
            "status", "error_message", "received_at", "processed_at",
        ]
        read_only_fields = fields
