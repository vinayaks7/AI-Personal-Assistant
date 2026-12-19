import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

PASSWORD = 'correct-horse-battery-staple'


def _make_user(username):
    return get_user_model().objects.create_user(
        username=username,
        email=f'{username}@example.com',
        password=PASSWORD,
    )


def _client_for(user):
    client = APIClient()
    access = str(RefreshToken.for_user(user).access_token)
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
    return client


@pytest.fixture
def user(db):
    return _make_user('alice')


@pytest.fixture
def other_user(db):
    return _make_user('bob')


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def auth_client(user):
    return _client_for(user)


@pytest.fixture
def other_client(other_user):
    return _client_for(other_user)
