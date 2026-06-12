from django.urls import path

from .views import EventDetailView, EventIngestView

urlpatterns = [
    path("", EventIngestView.as_view(), name="event-ingest"),
    path("<uuid:pk>/", EventDetailView.as_view(), name="event-detail"),
]
