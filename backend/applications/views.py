from datetime import timedelta

from django.db.models import Count
from django.utils import timezone
from rest_framework.decorators import action
from rest_framework.response import Response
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

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Dashboard numbers for the logged-in user."""
        queryset = self.get_queryset()

        # Start every status at 0 so the response always has all five keys.
        by_status = {value: 0 for value in Application.Status.values}

        # One query: SELECT status, COUNT(id) ... WHERE user_id = <you> GROUP BY status
        rows = (
            queryset
            .values("status")
            .annotate(count=Count("id"))
            .order_by()
        )
        for row in rows:
            by_status[row["status"]] = row["count"]

        thirty_days_ago = timezone.localdate() - timedelta(days=30)
        applied_last_30_days = queryset.filter(
            applied_date__gte=thirty_days_ago
        ).count()

        return Response({
            "total": sum(by_status.values()),
            "by_status": by_status,
            "applied_last_30_days": applied_last_30_days,
        })
