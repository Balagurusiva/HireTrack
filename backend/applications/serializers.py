from rest_framework import serializers

from .models import Application


class ApplicationSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(
        source="get_status_display",
        read_only=True
    )

    class Meta:
        model = Application
        fields = (
            "id",
            "company",
            "role",
            "status",
            "status_display",
            "job_url",
            "location",
            "salary_min",
            "salary_max",
            "applied_date",
            "notes",
            "position",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "position", "created_at", "updated_at")

    def validate(self, attrs):
        salary_min = attrs.get("salary_min", getattr(
            self.instance, "salary_min", None))
        salary_max = attrs.get("salary_max", getattr(
            self.instance, "salary_max", None))

        if salary_min is not None and salary_max is not None and salary_min > salary_max:
            raise serializers.ValidationError(
                {"salary_max": "Must be greater than or equal to salary_min."}
            )

        return attrs


class ApplicationMoveSerializer(serializers.Serializer):
    """Input for POST /api/applications/<id>/move/."""

    status = serializers.ChoiceField(choices=Application.Status.choices)
    position = serializers.IntegerField(min_value=0, required=False)
