from datetime import timedelta

from django.db import transaction
from django.db.models import Count, F, Max
from django.utils import timezone
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import viewsets

from .models import Application
from .serializers import ApplicationMoveSerializer, ApplicationSerializer


class ApplicationViewSet(viewsets.ModelViewSet):
    """CRUD for the logged-in user's job applications."""

    serializer_class = ApplicationSerializer

    # ?status=applied
    filterset_fields = ["status"]

    # ?search=acme  (case-insensitive, matches any of these)
    search_fields = ["company", "role", "location", "notes"]

    # ?ordering=-applied_date  (only these fields may be sorted on)
    ordering_fields = ["created_at", "updated_at", "applied_date", "company", "salary_max", "position"]

    # used when no ?ordering= is given
    ordering = ["-created_at"]

    def get_queryset(self):
        # Only ever look at the current user's rows.
        return Application.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        # Owner comes from the JWT, never from the request body.
        # New cards go to the bottom of their column.
        status = serializer.validated_data.get("status", Application.Status.WISHLIST)
        last = (
            self.get_queryset()
            .filter(status=status)
            .aggregate(Max("position"))["position__max"]
        )
        position = 0 if last is None else last + 1
        serializer.save(user=self.request.user, position=position)

    def perform_update(self, serializer):
        # A PATCH/PUT that changes status sends the card to the bottom of the
        # new column (and closes the gap in the old one) via move_to().
        instance = serializer.instance
        new_status = serializer.validated_data.pop("status", instance.status)
        with transaction.atomic():
            if new_status != instance.status:
                instance.move_to(new_status)
            serializer.save()

    def perform_destroy(self, instance):
        # Close the gap: cards below the deleted one move up one place.
        with transaction.atomic():
            list(self.get_queryset().select_for_update())  # same lock as move_to
            instance.refresh_from_db(fields=["status", "position"])
            self.get_queryset().filter(
                status=instance.status, position__gt=instance.position
            ).update(position=F("position") - 1)
            instance.delete()

    @action(detail=True, methods=["post"])
    def move(self, request, pk=None):
        """Move a card: {"status": "interview", "position": 0}."""
        application = self.get_object()  # 404 if it isn't yours

        input_serializer = ApplicationMoveSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        application.move_to(
            input_serializer.validated_data["status"],
            input_serializer.validated_data.get("position"),
        )
        return Response(self.get_serializer(application).data)

    @action(detail=False, methods=["get"])
    def board(self, request):
        """Every column with its cards in position order (not paginated)."""
        # Start every status with [] so empty columns are still in the response.
        columns = {value: [] for value in Application.Status.values}

        cards = self.get_queryset().order_by("status", "position")
        for card in self.get_serializer(cards, many=True).data:
            columns[card["status"]].append(card)

        return Response(columns)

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
