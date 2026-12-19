from django.db import transaction

from apps.activity.models import ActivityType
from apps.activity.services import record_activity
from apps.common.services import apply_updates
from apps.preferences.services import ensure_preferences

from .models import UserProfile


def ensure_profile(user):
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def ensure_user_defaults(user):
    ensure_profile(user)
    ensure_preferences(user)


@transaction.atomic
def update_profile(profile, data):
    changed = apply_updates(profile, data)
    if changed:
        record_activity(
            user=profile.user,
            activity_type=ActivityType.PROFILE_UPDATED,
            description='Profile updated.',
            metadata={'fields': changed},
        )
    return profile
