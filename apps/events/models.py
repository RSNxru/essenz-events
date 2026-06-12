"""Modelo de eventos: el registro canónico de todo lo que ocurre en Essenz.

El estado del procesamiento vive aquí (no en Redis): Redis es efímero,
la tabla de eventos es la fuente de verdad y la pista de auditoría.
"""
import uuid

from django.db import models


class Event(models.Model):
    """Un evento de dominio recibido de cualquier microservicio Essenz."""

    class Status(models.TextChoices):
        RECEIVED = "RECEIVED", "Recibido"
        PROCESSING = "PROCESSING", "Procesando"
        PROCESSED = "PROCESSED", "Procesado"
        FAILED = "FAILED", "Fallido"

    # UUID público: los productores pueden referenciar el evento sin exponer PKs
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Convención de nombres: "<dominio>.<acción>" -> "user.registered", "order.paid"
    event_type = models.CharField(
        "tipo de evento", max_length=120, db_index=True,
        help_text='Formato "<dominio>.<acción>", ej. "user.registered".',
    )

    # Servicio que origina el evento: "essenz-auth", "essenz-billing", etc.
    source = models.CharField("origen", max_length=80, db_index=True)

    # Datos del evento tal como los envió el productor
    payload = models.JSONField("payload", default=dict, blank=True)

    status = models.CharField(
        "estado", max_length=12, choices=Status.choices,
        default=Status.RECEIVED, db_index=True,
    )

    # Diagnóstico cuando status == FAILED
    error_message = models.TextField("mensaje de error", blank=True, default="")

    received_at = models.DateTimeField("recibido", auto_now_add=True)
    processed_at = models.DateTimeField("procesado", null=True, blank=True)

    class Meta:
        verbose_name = "evento"
        verbose_name_plural = "eventos"
        ordering = ["-received_at"]
        indexes = [
            models.Index(fields=["event_type", "status"]),
        ]

    def __str__(self):
        return f"{self.event_type} <{self.source}> [{self.status}]"
