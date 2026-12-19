PASSWORD = 'correct-horse-battery-staple'
TASKS_URL = '/api/v1/tasks/'
TOKEN_URL = '/api/v1/auth/token/'
REFRESH_URL = '/api/v1/auth/token/refresh/'
BLACKLIST_URL = '/api/v1/auth/token/blacklist/'


def test_protected_endpoint_requires_authentication(api_client):
    response = api_client.get(TASKS_URL)

    assert response.status_code == 401
    assert response.json()['error']['code'] == 'unauthorized'


def test_invalid_token_is_rejected(api_client):
    api_client.credentials(HTTP_AUTHORIZATION='Bearer not-a-real-token')

    response = api_client.get(TASKS_URL)

    assert response.status_code == 401


def test_obtain_token_pair_with_valid_credentials(api_client, user):
    response = api_client.post(TOKEN_URL, {'username': user.username, 'password': PASSWORD}, format='json')

    assert response.status_code == 200
    assert {'access', 'refresh'} <= response.json().keys()


def test_obtain_token_with_wrong_password_fails(api_client, user):
    response = api_client.post(TOKEN_URL, {'username': user.username, 'password': 'wrong'}, format='json')

    assert response.status_code == 401


def test_refresh_rotates_and_blacklists_old_token(api_client, user):
    tokens = api_client.post(
        TOKEN_URL, {'username': user.username, 'password': PASSWORD}, format='json'
    ).json()

    rotated = api_client.post(REFRESH_URL, {'refresh': tokens['refresh']}, format='json')
    reused = api_client.post(REFRESH_URL, {'refresh': tokens['refresh']}, format='json')

    assert rotated.status_code == 200
    assert 'refresh' in rotated.json()
    assert reused.status_code == 401


def test_blacklist_revokes_refresh_token(api_client, user):
    tokens = api_client.post(
        TOKEN_URL, {'username': user.username, 'password': PASSWORD}, format='json'
    ).json()

    blacklisted = api_client.post(BLACKLIST_URL, {'refresh': tokens['refresh']}, format='json')
    refresh = api_client.post(REFRESH_URL, {'refresh': tokens['refresh']}, format='json')

    assert blacklisted.status_code == 200
    assert refresh.status_code == 401


def test_api_schema_and_docs_are_public(api_client):
    schema = api_client.get('/api/v1/schema/?format=json')
    docs = api_client.get('/api/v1/docs/')

    assert schema.status_code == 200
    assert '/api/v1/tasks/' in schema.json()['paths']
    assert docs.status_code == 200
