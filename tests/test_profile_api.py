from apps.accounts.models import UserProfile
from apps.activity.models import ActivityLog, ActivityType

PROFILE_URL = '/api/v1/profile/'


def test_profile_is_created_with_user(user):
    profile = UserProfile.objects.get(user=user)

    assert profile.timezone == 'Asia/Kolkata'
    assert profile.display_name == ''


def test_get_profile_returns_defaults(auth_client):
    response = auth_client.get(PROFILE_URL)

    assert response.status_code == 200
    body = response.json()
    assert body['timezone'] == 'Asia/Kolkata'
    assert body['display_name'] == ''
    assert 'user' not in body


def test_put_profile_updates_fields_and_logs_activity(auth_client, user):
    response = auth_client.put(
        PROFILE_URL, {'display_name': 'Alice', 'timezone': 'Europe/London'}, format='json'
    )

    assert response.status_code == 200
    assert response.json()['display_name'] == 'Alice'
    assert UserProfile.objects.get(user=user).timezone == 'Europe/London'
    assert ActivityLog.objects.filter(user=user, activity_type=ActivityType.PROFILE_UPDATED).exists()


def test_put_profile_rejects_unknown_timezone(auth_client):
    response = auth_client.put(PROFILE_URL, {'timezone': 'Mars/Olympus'}, format='json')

    assert response.status_code == 400
    error = response.json()['error']
    assert error['code'] == 'validation_error'
    assert 'timezone' in error['details']


def test_put_profile_cannot_reassign_owner(auth_client, user, other_user):
    auth_client.put(PROFILE_URL, {'display_name': 'x', 'user': other_user.id}, format='json')

    assert UserProfile.objects.get(user=user).display_name == 'x'
    assert not UserProfile.objects.filter(user=other_user, display_name='x').exists()


def test_profile_patch_is_not_allowed(auth_client):
    response = auth_client.patch(PROFILE_URL, {'display_name': 'x'}, format='json')

    assert response.status_code == 405


def test_profile_requires_authentication(api_client):
    assert api_client.get(PROFILE_URL).status_code == 401


def test_each_user_sees_only_their_own_profile(auth_client, other_client, user, other_user):
    auth_client.put(PROFILE_URL, {'display_name': 'Alice'}, format='json')
    other_client.put(PROFILE_URL, {'display_name': 'Bob'}, format='json')

    assert auth_client.get(PROFILE_URL).json()['display_name'] == 'Alice'
    assert other_client.get(PROFILE_URL).json()['display_name'] == 'Bob'
