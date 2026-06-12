"""Enrutamiento raíz de Essenz Events.

Las APIs se versionan bajo /api/v1/ para poder evolucionar
sin romper a los servicios productores de eventos del ecosistema.
"""
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

urlpatterns = [
    path("admin/", admin.site.urls),

    # API v1
    path("api/v1/events/", include("apps.events.urls")),

    # Documentación viva (OpenAPI 3)
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),

    # Healthcheck para orquestadores / balanceadores
    path("health/", include("apps.core.urls")),
]
