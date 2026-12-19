from datetime import time

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.common.models import TimestampedModel, UUIDPrimaryKeyModel


class Weekday(models.IntegerChoices):
    MONDAY = 0, 'Monday'
    TUESDAY = 1, 'Tuesday'
    WEDNESDAY = 2, 'Wednesday'
    THURSDAY = 3, 'Thursday'
    FRIDAY = 4, 'Friday'
    SATURDAY = 5, 'Saturday'
    SUNDAY = 6, 'Sunday'


class EscalationLevel(models.TextChoices):
    LOW = 'low', 'Low'
    MODERATE = 'moderate', 'Moderate'
    HIGH = 'high', 'High'


class PreferredInterface(models.TextChoices):
    WHATSAPP = 'whatsapp', 'WhatsApp'
    WEB = 'web', 'Web dashboard'


class UserPreference(UUIDPrimaryKeyModel, TimestampedModel):
    # Report times are interpreted in the user's profile timezone.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='preferences',
    )
    daily_report_time = models.TimeField(default=time(21, 0))
    weekly_report_day = models.PositiveSmallIntegerField(
        choices=Weekday.choices,
        default=Weekday.SUNDAY,
    )
    weekly_report_time = models.TimeField(default=time(18, 0))
    # Capped at 28 so the report day exists in every month.
    monthly_report_day = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(28)],
    )
    monthly_report_time = models.TimeField(null=True, blank=True)
    escalation_level = models.CharField(
        max_length=16,
        choices=EscalationLevel.choices,
        default=EscalationLevel.MODERATE,
    )
    preferred_interface = models.CharField(
        max_length=16,
        choices=PreferredInterface.choices,
        default=PreferredInterface.WHATSAPP,
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                name='preference_weekly_day_range',
                condition=Q(weekly_report_day__lte=6),
            ),
            models.CheckConstraint(
                name='preference_monthly_day_range',
                condition=Q(monthly_report_day__gte=1, monthly_report_day__lte=28),
            ),
        ]

    def __str__(self):
        return f'Preferences({self.user_id})'
