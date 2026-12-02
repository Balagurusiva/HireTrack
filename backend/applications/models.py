from django.conf import settings
from django.db import models, transaction
from django.db.models import F

from core.models import TimeStampModel


class Application(TimeStampModel):
    class Status(models.TextChoices):
        WISHLIST = "wishlist", "Wishlist" #value stored, value showed on ui dropdown
        APPLIED = "applied", "Applied"
        INTERVIEW = "interview", "Interview"
        OFFER = "offer", "Offer"
        REJECTED = "rejected", "Rejected"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='applications'
    )

    company = models.CharField(max_length=200)
    role = models.CharField(max_length=200)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.WISHLIST,
    )
    job_url = models.URLField(blank=True)
    location = models.CharField(max_length=200, blank=True)
    salary_min = models.PositiveIntegerField(null=True, blank=True)
    salary_max = models.PositiveIntegerField(null=True, blank=True)
    applied_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "status", "position"]),
        ]

    def __str__(self):
        return f"{self.role} at {self.company}"

    def move_to(self, new_status, new_position=None):
        """
        Put this card in column `new_status` at `new_position` (0 = top).
        None means "bottom of the column".
        Shifts the other cards so each column stays 0, 1, 2, ... with no gaps.
        """
        with transaction.atomic():
            # Lock all of this user's cards until the transaction ends, so two
            # moves at the same time wait in line instead of mixing up numbers.
            list(Application.objects.select_for_update().filter(user_id=self.user_id))

            # Re-read our own column/position now that nobody else can change them.
            self.refresh_from_db(fields=["status", "position"])
            old_status, old_position = self.status, self.position

            # The other cards in the target column (not this one).
            target = Application.objects.filter(
                user_id=self.user_id, status=new_status
            ).exclude(pk=self.pk)

            # Clamp: the lowest allowed spot is "just below the last card".
            bottom = target.count()
            if new_position is None or new_position > bottom:
                new_position = bottom

            if new_status == old_status:
                if new_position < old_position:
                    # Moving up: cards between the new and old spot slide down one.
                    target.filter(
                        position__gte=new_position, position__lt=old_position
                    ).update(position=F("position") + 1)
                elif new_position > old_position:
                    # Moving down: cards between the old and new spot slide up one.
                    target.filter(
                        position__gt=old_position, position__lte=new_position
                    ).update(position=F("position") - 1)
            else:
                # Leaving the old column: close the gap we leave behind.
                Application.objects.filter(
                    user_id=self.user_id, status=old_status, position__gt=old_position
                ).update(position=F("position") - 1)
                # Entering the new column: open a gap at the new spot.
                target.filter(position__gte=new_position).update(
                    position=F("position") + 1
                )

            self.status = new_status
            self.position = new_position
            self.save(update_fields=["status", "position", "updated_at"])
