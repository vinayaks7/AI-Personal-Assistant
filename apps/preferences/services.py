from django.db import transaction

from apps.activity.models import ActivityType
from apps.activity.services import record_activity
from apps.common.services import apply_updates

from .models import UserPreference


def ensure_preferences(user):
    preferences, _ = UserPreference.objects.get_or_create(user=user)
    return preferences


@transaction.atomic
def update_preferences(preferences, data):
    changed = apply_updates(preferences, data)
    if changed:
        record_activity(
            user=preferences.user,
            activity_type=ActivityType.PREFERENCES_UPDATED,
            description='Preferences updated.',
            metadata={'fields': changed},
        )
    return preferences
