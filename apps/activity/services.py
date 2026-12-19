from .models import ActivityLog


def record_activity(*, user, activity_type, description, task=None, metadata=None):
    return ActivityLog.objects.create(
        user=user,
        task=task,
        activity_type=activity_type,
        description=description[:255],
        metadata=metadata or {},
    )
