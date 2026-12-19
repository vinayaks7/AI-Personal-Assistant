import logging

from django.db import transaction
from django.utils import timezone

from apps.activity.models import ActivityType
from apps.activity.services import record_activity
from apps.common.services import assign_changes

from .models import Task, TaskStatus

logger = logging.getLogger(__name__)


def _sync_completion(task):
    if task.status == TaskStatus.DONE:
        if task.completed_at is None:
            task.completed_at = timezone.now()
    else:
        task.completed_at = None


@transaction.atomic
def create_task(*, user, data):
    task = Task(user=user, **data)
    _sync_completion(task)
    task.save()
    record_activity(
        user=user,
        task=task,
        activity_type=ActivityType.TASK_CREATED,
        description=f'Task created: {task.title}',
        metadata={'status': task.status, 'priority': task.priority},
    )
    logger.info('Task created id=%s user_id=%s', task.id, user.pk)
    return task


@transaction.atomic
def update_task(task, data):
    previous_status = task.status
    changed = assign_changes(task, data)
    _sync_completion(task)
    task.save()

    if not changed:
        return task

    if task.status == TaskStatus.DONE and previous_status != TaskStatus.DONE:
        activity_type, description = ActivityType.TASK_COMPLETED, f'Task completed: {task.title}'
    elif previous_status == TaskStatus.DONE and task.status != TaskStatus.DONE:
        activity_type, description = ActivityType.TASK_REOPENED, f'Task reopened: {task.title}'
    else:
        activity_type, description = ActivityType.TASK_UPDATED, f'Task updated: {task.title}'

    record_activity(
        user=task.user,
        task=task,
        activity_type=activity_type,
        description=description,
        metadata={'fields': changed},
    )
    return task


@transaction.atomic
def delete_task(task):
    # The task FK is set to NULL on delete, so the title is kept in metadata.
    record_activity(
        user=task.user,
        activity_type=ActivityType.TASK_DELETED,
        description=f'Task deleted: {task.title}',
        metadata={'task_id': str(task.id), 'title': task.title},
    )
    logger.info('Task deleted id=%s user_id=%s', task.id, task.user_id)
    task.delete()
