"""Admin de eventos: consola de auditoría del hub."""
from django.contrib import admin

from .models import Event


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("id", "event_type", "source", "status", "received_at", "processed_at")
    list_filter = ("status", "source", "event_type")
    search_fields = ("id", "event_type", "source")
    readonly_fields = (
        "id", "event_type", "source", "payload",
        "status", "error_message", "received_at", "processed_at",
    )
    ordering = ("-received_at",)

    # Los eventos son inmutables: se crean por API, nunca a mano
    def has_add_permission(self, request):
        return False
