from django.db.utils import OperationalError
from django.db import connection

HEALTH_URL = '/api/v1/health/'


def test_health_is_public_and_reports_ok(api_client, db):
    response = api_client.get(HEALTH_URL)

    assert response.status_code == 200
    assert response.json() == {'status': 'ok', 'database': 'ok'}


def test_health_reports_unavailable_database(api_client, monkeypatch):
    def broken_cursor(*args, **kwargs):
        raise OperationalError('connection refused')

    monkeypatch.setattr(connection, 'cursor', broken_cursor)

    response = api_client.get(HEALTH_URL)

    assert response.status_code == 503
    assert response.json() == {'status': 'degraded', 'database': 'unavailable'}
