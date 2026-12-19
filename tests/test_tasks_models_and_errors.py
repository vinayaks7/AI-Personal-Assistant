import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone
from datetime import timedelta

from apps.activity.models import ActivityLog, ActivityType
from apps.common.exceptions import custom_exception_handler
from apps.tasks.models import Task, TaskStatus


def test_done_task_requires_completed_at(user):
    with pytest.raises(IntegrityError), transaction.atomic():
        Task.objects.create(user=user, title='Bad', status=TaskStatus.DONE, completed_at=None)


def test_due_before_scheduled_violates_constraint(user):
    now = timezone.now()
    with pytest.raises(IntegrityError), transaction.atomic():
        Task.objects.create(
            user=user,
            title='Bad times',
            scheduled_at=now + timedelta(days=2),
            due_at=now + timedelta(days=1),
        )


def test_deleting_user_cascades_owned_data(user):
    Task.objects.create(user=user, title='Gone')
    ActivityLog.objects.create(user=user, activity_type=ActivityType.TASK_CREATED)

    user.delete()

    assert not Task.objects.exists()
    assert not ActivityLog.objects.exists()


def test_deleting_task_nulls_activity_reference(user):
    task = Task.objects.create(user=user, title='Linked')
    log = ActivityLog.objects.create(user=user, task=task, activity_type=ActivityType.TASK_CREATED)

    task.delete()

    log.refresh_from_db()
    assert log.task is None


def test_unhandled_exception_returns_error_envelope():
    response = custom_exception_handler(RuntimeError('boom'), {})

    assert response.status_code == 500
    assert response.data['error']['code'] == 'server_error'
    assert 'boom' not in response.data['error']['message']
