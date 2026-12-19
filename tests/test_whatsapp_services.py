from io import StringIO

import pytest
import requests
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.activity.models import ActivityLog, ActivityType
from apps.whatsapp import services
from apps.whatsapp.models import DeliveryStatus, MessageDirection, WhatsAppMessage

RECIPIENT = '+15551234567'
ACCESS_TOKEN = 'test-access-token'


class FakeResponse:
    def __init__(self, status_code=200, json_data=None):
        self.status_code = status_code
        self._json = json_data

    def json(self):
        if self._json is None:
            raise ValueError('no json')
        return self._json


@pytest.fixture
def wa_settings(settings):
    settings.WHATSAPP_ACCESS_TOKEN = ACCESS_TOKEN
    settings.WHATSAPP_PHONE_NUMBER_ID = '123456789'
    settings.WHATSAPP_API_VERSION = 'v99.0'
    return settings


@pytest.fixture
def fake_post(monkeypatch):
    calls = []

    def install(response=None, exc=None):
        def _post(url, **kwargs):
            calls.append((url, kwargs))
            if exc is not None:
                raise exc
            return response

        monkeypatch.setattr(services.requests, 'post', _post)
        return calls

    return install


@pytest.mark.django_db
def test_send_success_records_outbound_message(wa_settings, fake_post, user):
    user.profile.phone_number = RECIPIENT
    user.profile.save()
    calls = fake_post(FakeResponse(200, {'messages': [{'id': 'wamid.OK1'}]}))

    result = services.send_whatsapp_text_message(RECIPIENT, 'Time to check in')

    assert result == {'ok': True, 'message_id': 'wamid.OK1', 'error': None}
    url, kwargs = calls[0]
    assert url == 'https://graph.facebook.com/v99.0/123456789/messages'
    assert kwargs['headers']['Authorization'] == f'Bearer {ACCESS_TOKEN}'
    assert kwargs['timeout'] == services.GRAPH_TIMEOUT
    assert kwargs['json']['to'] == '15551234567'
    assert kwargs['json']['text']['body'] == 'Time to check in'

    message = WhatsAppMessage.objects.get(meta_message_id='wamid.OK1')
    assert message.direction == MessageDirection.OUTBOUND
    assert message.status == DeliveryStatus.ACCEPTED
    assert message.user == user
    assert ActivityLog.objects.filter(user=user, activity_type=ActivityType.WHATSAPP_MESSAGE_SENT).exists()


@pytest.mark.django_db
def test_send_to_unknown_recipient_stores_message_without_user(wa_settings, fake_post):
    fake_post(FakeResponse(200, {'messages': [{'id': 'wamid.OK2'}]}))

    services.send_whatsapp_text_message(RECIPIENT, 'hello')

    assert WhatsAppMessage.objects.get(meta_message_id='wamid.OK2').user is None


@pytest.mark.django_db
def test_meta_api_error_is_returned_without_leaking_token(wa_settings, fake_post, caplog):
    error_body = {'error': {'code': 190, 'message': 'Invalid OAuth access token.'}}
    fake_post(FakeResponse(401, error_body))

    result = services.send_whatsapp_text_message(RECIPIENT, 'hello')

    assert result['ok'] is False
    assert 'HTTP 401' in result['error']
    assert 'Invalid OAuth access token.' in result['error']
    assert ACCESS_TOKEN not in result['error']
    assert ACCESS_TOKEN not in caplog.text
    assert not WhatsAppMessage.objects.exists()


@pytest.mark.django_db
def test_timeout_is_reported(wa_settings, fake_post):
    fake_post(exc=requests.Timeout())

    result = services.send_whatsapp_text_message(RECIPIENT, 'hello')

    assert result['ok'] is False
    assert 'timed out' in result['error']


@pytest.mark.django_db
def test_network_failure_is_reported_without_raising(wa_settings, fake_post):
    fake_post(exc=requests.ConnectionError('boom'))

    result = services.send_whatsapp_text_message(RECIPIENT, 'hello')

    assert result['ok'] is False
    assert 'Network error' in result['error']


@pytest.mark.django_db
def test_unexpected_success_body_is_reported(wa_settings, fake_post):
    fake_post(FakeResponse(200, {'unexpected': True}))

    result = services.send_whatsapp_text_message(RECIPIENT, 'hello')

    assert result['ok'] is False


@pytest.mark.django_db
def test_missing_configuration_skips_network_call(settings, fake_post):
    settings.WHATSAPP_ACCESS_TOKEN = ''
    settings.WHATSAPP_PHONE_NUMBER_ID = '123456789'
    settings.WHATSAPP_API_VERSION = 'v99.0'
    calls = fake_post(FakeResponse(200, {'messages': [{'id': 'x'}]}))

    result = services.send_whatsapp_text_message(RECIPIENT, 'hello')

    assert result['ok'] is False
    assert 'WHATSAPP_ACCESS_TOKEN' in result['error']
    assert calls == []


@pytest.mark.django_db
def test_invalid_recipient_or_empty_message_skips_network_call(wa_settings, fake_post):
    calls = fake_post(FakeResponse(200, {'messages': [{'id': 'x'}]}))

    assert services.send_whatsapp_text_message('not-a-number', 'hello')['ok'] is False
    assert services.send_whatsapp_text_message(RECIPIENT, '   ')['ok'] is False
    assert calls == []


@pytest.mark.django_db
def test_management_command_reports_success(wa_settings, fake_post):
    fake_post(FakeResponse(200, {'messages': [{'id': 'wamid.CMD'}]}))
    out = StringIO()

    call_command('send_test_whatsapp_message', '--to', RECIPIENT, '--message', 'hi', stdout=out)

    assert 'wamid.CMD' in out.getvalue()


@pytest.mark.django_db
def test_management_command_fails_loudly_when_config_missing(settings, fake_post):
    settings.WHATSAPP_ACCESS_TOKEN = ''
    settings.WHATSAPP_PHONE_NUMBER_ID = ''
    settings.WHATSAPP_API_VERSION = ''
    calls = fake_post(FakeResponse(200, {'messages': [{'id': 'x'}]}))

    with pytest.raises(CommandError, match='Missing configuration'):
        call_command('send_test_whatsapp_message', '--to', RECIPIENT, '--message', 'hi')
    assert calls == []


@pytest.mark.django_db
def test_management_command_reports_api_failure(wa_settings, fake_post):
    fake_post(FakeResponse(400, {'error': {'code': 100, 'message': 'Bad request'}}))

    with pytest.raises(CommandError, match='Send failed'):
        call_command('send_test_whatsapp_message', '--to', RECIPIENT, '--message', 'hi')
