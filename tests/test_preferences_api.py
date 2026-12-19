from apps.preferences.models import UserPreference

PREFERENCES_URL = '/api/v1/preferences/'


def test_preferences_are_created_with_user_defaults(user):
    preferences = UserPreference.objects.get(user=user)

    assert preferences.daily_report_time.isoformat() == '21:00:00'
    assert preferences.weekly_report_day == 6
    assert preferences.weekly_report_time.isoformat() == '18:00:00'
    assert preferences.monthly_report_day == 1
    assert preferences.monthly_report_time is None
    assert preferences.escalation_level == 'moderate'
    assert preferences.preferred_interface == 'whatsapp'


def test_get_preferences_returns_defaults(auth_client):
    response = auth_client.get(PREFERENCES_URL)

    assert response.status_code == 200
    body = response.json()
    assert body['daily_report_time'] == '21:00:00'
    assert body['weekly_report_day'] == 6
    assert body['monthly_report_time'] is None


def test_put_preferences_updates_values(auth_client):
    response = auth_client.put(
        PREFERENCES_URL,
        {
            'daily_report_time': '20:30:00',
            'weekly_report_day': 5,
            'monthly_report_day': 15,
            'monthly_report_time': '10:00:00',
            'escalation_level': 'high',
            'preferred_interface': 'web',
        },
        format='json',
    )

    assert response.status_code == 200
    body = response.json()
    assert body['daily_report_time'] == '20:30:00'
    assert body['monthly_report_time'] == '10:00:00'
    assert body['escalation_level'] == 'high'


def test_put_preferences_rejects_out_of_range_monthly_day(auth_client):
    response = auth_client.put(PREFERENCES_URL, {'monthly_report_day': 29}, format='json')

    assert response.status_code == 400
    assert 'monthly_report_day' in response.json()['error']['details']


def test_put_preferences_rejects_invalid_weekday(auth_client):
    response = auth_client.put(PREFERENCES_URL, {'weekly_report_day': 7}, format='json')

    assert response.status_code == 400


def test_each_user_has_isolated_preferences(auth_client, other_client):
    auth_client.put(PREFERENCES_URL, {'escalation_level': 'high'}, format='json')

    assert other_client.get(PREFERENCES_URL).json()['escalation_level'] == 'moderate'


def test_preferences_require_authentication(api_client):
    assert api_client.get(PREFERENCES_URL).status_code == 401
