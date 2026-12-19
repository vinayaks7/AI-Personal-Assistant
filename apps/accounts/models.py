from django.conf import settings
from django.db import models

from apps.accounts.validators import e164_validator
from apps.common.models import TimestampedModel, UUIDPrimaryKeyModel

DEFAULT_TIMEZONE = 'Asia/Kolkata'


class UserProfile(UUIDPrimaryKeyModel, TimestampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    display_name = models.CharField(max_length=150, blank=True)
    timezone = models.CharField(max_length=64, default=DEFAULT_TIMEZONE)
    # Set by staff only. Links an incoming WhatsApp sender to this account.
    phone_number = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
        validators=[e164_validator],
    )

    def __str__(self):
        return f'Profile({self.user_id})'
