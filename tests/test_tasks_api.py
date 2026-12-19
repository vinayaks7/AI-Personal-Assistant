from datetime import timedelta

from django.utils import timezone

from apps.activity.models import ActivityLog, ActivityType
from apps.tasks.models import Task, TaskPriority, TaskStatus

TASKS_URL = '/api/v1/tasks/'


def _detail_url(task_id):
    return f'{TASKS_URL}{task_id}/'


def test_create_task_with_minimal_payload_applies_defaults(auth_client, user):
    response = auth_client.post(TASKS_URL, {'title': 'Write report'}, format='json')

    assert response.status_code == 201
    body = response.json()
    assert body['status'] == TaskStatus.TODO
    assert body['priority'] == TaskPriority.MEDIUM
    assert body['completed_at'] is None
    assert 'user' not in body
    assert Task.objects.get(pk=body['id']).user == user


def test_create_task_ignores_client_supplied_owner(auth_client, user, other_user):
    response = auth_client.post(TASKS_URL, {'title': 'Mine', 'user': other_user.id}, format='json')

    assert response.status_code == 201
    assert Task.objects.get(pk=response.json()['id']).user == user


def test_create_task_logs_activity(auth_client, user):
    response = auth_client.post(TASKS_URL, {'title': 'Logged'}, format='json')

    assert ActivityLog.objects.filter(
        user=user, task_id=response.json()['id'], activity_type=ActivityType.TASK_CREATED
    ).exists()


def test_blank_title_is_rejected(auth_client):
    response = auth_client.post(TASKS_URL, {'title': '   '}, format='json')

    assert response.status_code == 400
    assert response.json()['error']['code'] == 'validation_error'
    assert 'title' in response.json()['error']['details']


def test_due_before_scheduled_is_rejected(auth_client):
    now = timezone.now()
    response = auth_client.post(
        TASKS_URL,
        {
            'title': 'Bad times',
            'scheduled_at': (now + timedelta(days=2)).isoformat(),
            'due_at': (now + timedelta(days=1)).isoformat(),
        },
        format='json',
    )

    assert response.status_code == 400
    assert 'due_at' in response.json()['error']['details']


def test_recurrence_rule_must_start_with_freq(auth_client):
    response = auth_client.post(
        TASKS_URL, {'title': 'Daily', 'recurrence_rule': 'every day'}, format='json'
    )

    assert response.status_code == 400
    assert 'recurrence_rule' in response.json()['error']['details']


def test_valid_recurrence_rule_is_accepted(auth_client):
    response = auth_client.post(
        TASKS_URL, {'title': 'Daily', 'recurrence_rule': 'FREQ=DAILY'}, format='json'
    )

    assert response.status_code == 201


def test_negative_estimate_is_rejected(auth_client):
    response = auth_client.post(
        TASKS_URL, {'title': 'Neg', 'estimated_duration_minutes': -5}, format='json'
    )

    assert response.status_code == 400


def test_list_is_paginated(auth_client, user):
    Task.objects.bulk_create([Task(user=user, title=f'Task {i}') for i in range(25)])

    response = auth_client.get(TASKS_URL)

    body = response.json()
    assert response.status_code == 200
    assert body['count'] == 25
    assert len(body['results']) == 20
    assert body['next'] is not None


def test_list_only_returns_own_tasks(auth_client, user, other_user):
    Task.objects.create(user=user, title='Mine')
    Task.objects.create(user=other_user, title='Theirs')

    titles = [item['title'] for item in auth_client.get(TASKS_URL).json()['results']]

    assert titles == ['Mine']


def test_filter_by_status(auth_client, user):
    Task.objects.create(user=user, title='Open', status=TaskStatus.TODO)
    Task.objects.create(user=user, title='Closed', status=TaskStatus.DONE, completed_at=timezone.now())

    response = auth_client.get(TASKS_URL, {'status': TaskStatus.DONE})

    assert [item['title'] for item in response.json()['results']] == ['Closed']


def test_filter_by_due_range(auth_client, user):
    now = timezone.now()
    Task.objects.create(user=user, title='Soon', due_at=now + timedelta(days=1))
    Task.objects.create(user=user, title='Later', due_at=now + timedelta(days=10))

    response = auth_client.get(TASKS_URL, {'due_before': (now + timedelta(days=5)).isoformat()})

    assert [item['title'] for item in response.json()['results']] == ['Soon']


def test_ordering_by_title(auth_client, user):
    for title in ['charlie', 'alpha', 'bravo']:
        Task.objects.create(user=user, title=title)

    response = auth_client.get(TASKS_URL, {'ordering': 'title'})

    assert [item['title'] for item in response.json()['results']] == ['alpha', 'bravo', 'charlie']


def test_retrieve_own_task(auth_client, user):
    task = Task.objects.create(user=user, title='Mine')

    response = auth_client.get(_detail_url(task.id))

    assert response.status_code == 200
    assert response.json()['title'] == 'Mine'


def test_retrieve_other_users_task_returns_not_found(auth_client, other_user):
    task = Task.objects.create(user=other_user, title='Private')

    response = auth_client.get(_detail_url(task.id))

    assert response.status_code == 404
    assert response.json()['error']['code'] == 'not_found'


def test_patch_updates_title(auth_client, user):
    task = Task.objects.create(user=user, title='Old')

    response = auth_client.patch(_detail_url(task.id), {'title': 'New'}, format='json')

    assert response.status_code == 200
    task.refresh_from_db()
    assert task.title == 'New'
    assert ActivityLog.objects.filter(task=task, activity_type=ActivityType.TASK_UPDATED).exists()


def test_completing_task_sets_completed_at_and_logs(auth_client, user):
    task = Task.objects.create(user=user, title='Finish me')

    response = auth_client.patch(_detail_url(task.id), {'status': TaskStatus.DONE}, format='json')

    assert response.status_code == 200
    task.refresh_from_db()
    assert task.completed_at is not None
    assert ActivityLog.objects.filter(task=task, activity_type=ActivityType.TASK_COMPLETED).exists()


def test_reopening_task_clears_completed_at(auth_client, user):
    task = Task.objects.create(user=user, title='Reopen', status=TaskStatus.DONE, completed_at=timezone.now())

    response = auth_client.patch(_detail_url(task.id), {'status': TaskStatus.TODO}, format='json')

    assert response.status_code == 200
    task.refresh_from_db()
    assert task.completed_at is None
    assert ActivityLog.objects.filter(task=task, activity_type=ActivityType.TASK_REOPENED).exists()


def test_patch_other_users_task_returns_not_found(auth_client, other_user):
    task = Task.objects.create(user=other_user, title='Theirs')

    response = auth_client.patch(_detail_url(task.id), {'title': 'Hijack'}, format='json')

    assert response.status_code == 404
    task.refresh_from_db()
    assert task.title == 'Theirs'


def test_delete_own_task_keeps_history(auth_client, user):
    task = Task.objects.create(user=user, title='Remove me')

    response = auth_client.delete(_detail_url(task.id))

    assert response.status_code == 204
    assert not Task.objects.filter(pk=task.pk).exists()
    deleted_log = ActivityLog.objects.get(user=user, activity_type=ActivityType.TASK_DELETED)
    assert deleted_log.task is None
    assert deleted_log.metadata['title'] == 'Remove me'


def test_delete_other_users_task_returns_not_found(auth_client, other_user):
    task = Task.objects.create(user=other_user, title='Keep')

    response = auth_client.delete(_detail_url(task.id))

    assert response.status_code == 404
    assert Task.objects.filter(pk=task.pk).exists()


def test_put_is_not_allowed_on_tasks(auth_client, user):
    task = Task.objects.create(user=user, title='Put')

    response = auth_client.put(_detail_url(task.id), {'title': 'Put again'}, format='json')

    assert response.status_code == 405


def test_tasks_require_authentication(api_client):
    assert api_client.get(TASKS_URL).status_code == 401
