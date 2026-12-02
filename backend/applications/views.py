from rest_framework import viewsets

from .models import Application
from .serializers import ApplicationSerializer


class ApplicationViewSet(viewsets.ModelViewSet):
    """CRUD for the logged-in user's job applications."""

    serializer_class = ApplicationSerializer

    # ?status=applied
    filterset_fields = ["status"]

    # ?search=acme  (case-insensitive, matches any of these)
    search_fields = ["company", "role", "location", "notes"]

    # ?ordering=-applied_date  (only these fields may be sorted on)
    ordering_fields = ["created_at", "updated_at", "applied_date", "company", "salary_max"]

    # used when no ?ordering= is given
    ordering = ["-created_at"]

    def get_queryset(self):
        # Only ever look at the current user's rows.
        return Application.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        # Owner comes from the JWT, never from the request body.
        serializer.save(user=self.request.user)
