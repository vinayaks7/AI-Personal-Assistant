import hashlib
import hmac
import json

import pytest

from apps.accounts.validators import normalize_phone_number
from apps.activity.models import ActivityLog, ActivityType
from apps.whatsapp.models import DeliveryStatus, MessageDirection, WhatsAppMessage, WhatsAppStatusEvent

WEBHOOK_URL = '/api/v1/whatsapp/webhook/'
APP_SECRET = 'test-app-secret'
VERIFY_TOKEN = 'test-verify-token'
SENDER = '15551234567'
META = {'display_phone_number': '15550000000', 'phone_number_id': '123456789'}


@pytest.fixture
def wa_settings(settings):
    settings.WHATSAPP_APP_SECRET = APP_SECRET
    settings.WHATSAPP_VERIFY_TOKEN = VERIFY_TOKEN
    settings.WHATSAPP_ACCESS_TOKEN = 'test-access-token'
    settings.WHATSAPP_PHONE_NUMBER_ID = '123456789'
    settings.WHATSAPP_API_VERSION = 'v99.0'
    return settings


def _sign(body, secret=APP_SECRET):
    return 'sha256=' + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def _post_signed(client, payload, secret=APP_SECRET):
    body = json.dumps(payload).encode()
    return client.post(
        WEBHOOK_URL,
        data=body,
        content_type='application/json',
        HTTP_X_HUB_SIGNATURE_256=_sign(body, secret),
    )


def _inbound_payload(message_id='wamid.IN1', body='hello', wa_id=SENDER, msg_type='text'):
    message = {'from': wa_id, 'id': message_id, 'timestamp': '1767225600', 'type': msg_type}
    if msg_type == 'text':
        message['text'] = {'body': body}
    return {
        'object': 'whatsapp_business_account',
        'entry': [{'id': '1', 'changes': [{'field': 'messages', 'value': {
            'messaging_product': 'whatsapp',
            'metadata': META,
            'contacts': [{'profile': {'name': 'Alice'}, 'wa_id': wa_id}],
            'messages': [message],
        }}]}],
    }


def _status_payload(message_id, status, timestamp='1767225700', errors=None):
    entry = {'id': message_id, 'status': status, 'timestamp': timestamp, 'recipient_id': SENDER}
    if errors:
        entry['errors'] = errors
    return {
        'object': 'whatsapp_business_account',
        'entry': [{'id': '1', 'changes': [{'field': 'messages', 'value': {
            'messaging_product': 'whatsapp',
            'metadata': META,
            'statuses': [entry],
        }}]}],
    }


def _outbound(meta_id='wamid.OUT1', status=DeliveryStatus.ACCEPTED):
    return WhatsAppMessage.objects.create(
        wa_id=SENDER,
        meta_message_id=meta_id,
        direction=MessageDirection.OUTBOUND,
        message_type='text',
        text='hi',
        status=status,
    )


# Verification (GET)

@pytest.mark.django_db
def test_verification_returns_challenge_for_valid_token(api_client, wa_settings):
    response = api_client.get(WEBHOOK_URL, {
        'hub.mode': 'subscribe', 'hub.verify_token': VERIFY_TOKEN, 'hub.challenge': 'abc123',
    })

    assert response.status_code == 200
    assert response.content == b'abc123'


@pytest.mark.django_db
def test_verification_rejects_wrong_token(api_client, wa_settings):
    response = api_client.get(WEBHOOK_URL, {
        'hub.mode': 'subscribe', 'hub.verify_token': 'wrong', 'hub.challenge': 'abc123',
    })

    assert response.status_code == 403


@pytest.mark.django_db
@pytest.mark.parametrize('params', [
    {},
    {'hub.mode': 'subscribe', 'hub.verify_token': VERIFY_TOKEN},
    {'hub.verify_token': VERIFY_TOKEN, 'hub.challenge': 'x'},
    {'hub.mode': 'unsubscribe', 'hub.verify_token': VERIFY_TOKEN, 'hub.challenge': 'x'},
])
def test_verification_rejects_missing_or_malformed_parameters(api_client, wa_settings, params):
    assert api_client.get(WEBHOOK_URL, params).status_code == 403


@pytest.mark.django_db
def test_verification_fails_closed_when_token_not_configured(api_client, settings):
    settings.WHATSAPP_VERIFY_TOKEN = ''

    response = api_client.get(WEBHOOK_URL, {
        'hub.mode': 'subscribe', 'hub.verify_token': '', 'hub.challenge': 'x',
    })

    assert response.status_code == 403


def test_webhook_only_accepts_get_and_post(api_client, wa_settings):
    assert api_client.put(WEBHOOK_URL).status_code == 405


# Event delivery (POST)

@pytest.mark.django_db
def test_valid_signature_stores_inbound_text_message(api_client, wa_settings, user):
    user.profile.phone_number = '+15551234567'
    user.profile.save()

    response = _post_signed(api_client, _inbound_payload(body='I finished the report'))

    assert response.status_code == 200
    message = WhatsAppMessage.objects.get(meta_message_id='wamid.IN1')
    assert message.direction == MessageDirection.INBOUND
    assert message.wa_id == SENDER
    assert message.text == 'I finished the report'
    assert message.message_type == 'text'
    assert message.user == user
    assert message.message_timestamp is not None
    assert ActivityLog.objects.filter(user=user, activity_type=ActivityType.WHATSAPP_MESSAGE_RECEIVED).exists()


@pytest.mark.django_db
def test_invalid_signature_is_rejected_and_nothing_is_stored(api_client, wa_settings):
    response = _post_signed(api_client, _inbound_payload(), secret='wrong-secret')

    assert response.status_code == 403
    assert not WhatsAppMessage.objects.exists()


@pytest.mark.django_db
def test_missing_signature_header_is_rejected(api_client, wa_settings):
    body = json.dumps(_inbound_payload()).encode()

    response = api_client.post(WEBHOOK_URL, data=body, content_type='application/json')

    assert response.status_code == 403
    assert not WhatsAppMessage.objects.exists()


@pytest.mark.django_db
def test_tampered_body_fails_signature_check(api_client, wa_settings):
    original = json.dumps(_inbound_payload(body='original')).encode()
    tampered = original.replace(b'original', b'tampered')

    response = api_client.post(
        WEBHOOK_URL,
        data=tampered,
        content_type='application/json',
        HTTP_X_HUB_SIGNATURE_256=_sign(original),
    )

    assert response.status_code == 403


@pytest.mark.django_db
def test_events_are_refused_when_app_secret_missing(api_client, settings):
    settings.WHATSAPP_APP_SECRET = ''

    response = _post_signed(api_client, _inbound_payload(), secret='anything')

    assert response.status_code == 503
    assert not WhatsAppMessage.objects.exists()


@pytest.mark.django_db
def test_malformed_json_with_valid_signature_returns_400(api_client, wa_settings):
    body = b'{not json'

    response = api_client.post(
        WEBHOOK_URL, data=body, content_type='application/json', HTTP_X_HUB_SIGNATURE_256=_sign(body)
    )

    assert response.status_code == 400


@pytest.mark.django_db
def test_duplicate_inbound_event_creates_one_record(api_client, wa_settings):
    _post_signed(api_client, _inbound_payload(message_id='wamid.DUP'))
    response = _post_signed(api_client, _inbound_payload(message_id='wamid.DUP'))

    assert response.status_code == 200
    assert WhatsAppMessage.objects.filter(meta_message_id='wamid.DUP').count() == 1


@pytest.mark.django_db
def test_unknown_sender_is_stored_without_user(api_client, wa_settings):
    response = _post_signed(api_client, _inbound_payload(wa_id='19998887777', message_id='wamid.UNK'))

    assert response.status_code == 200
    message = WhatsAppMessage.objects.get(meta_message_id='wamid.UNK')
    assert message.user is None
    assert ActivityLog.objects.count() == 0


@pytest.mark.django_db
def test_non_text_message_is_stored_with_its_type(api_client, wa_settings):
    _post_signed(api_client, _inbound_payload(message_id='wamid.IMG', msg_type='image'))

    message = WhatsAppMessage.objects.get(meta_message_id='wamid.IMG')
    assert message.message_type == 'image'
    assert message.text == ''


@pytest.mark.django_db
def test_unsupported_webhook_field_is_ignored(api_client, wa_settings):
    payload = _inbound_payload()
    payload['entry'][0]['changes'][0]['field'] = 'account_update'

    response = _post_signed(api_client, payload)

    assert response.status_code == 200
    assert not WhatsAppMessage.objects.exists()


@pytest.mark.django_db
def test_non_business_object_is_acknowledged_and_ignored(api_client, wa_settings):
    response = _post_signed(api_client, {'object': 'page', 'entry': []})

    assert response.status_code == 200


@pytest.mark.django_db
def test_delivery_statuses_advance_forward_only(api_client, wa_settings):
    _outbound()

    _post_signed(api_client, _status_payload('wamid.OUT1', 'delivered', timestamp='1767225700'))
    _post_signed(api_client, _status_payload('wamid.OUT1', 'sent', timestamp='1767225600'))
    _post_signed(api_client, _status_payload('wamid.OUT1', 'read', timestamp='1767225800'))

    message = WhatsAppMessage.objects.get(meta_message_id='wamid.OUT1')
    assert message.status == DeliveryStatus.READ
    assert message.status_events.count() == 3


@pytest.mark.django_db
def test_failed_status_records_error_detail(api_client, wa_settings):
    _outbound()
    errors = [{'code': 131047, 'title': 'Re-engagement message'}]

    _post_signed(api_client, _status_payload('wamid.OUT1', 'failed', errors=errors))

    message = WhatsAppMessage.objects.get(meta_message_id='wamid.OUT1')
    assert message.status == DeliveryStatus.FAILED
    assert message.error_detail == 'Re-engagement message'


@pytest.mark.django_db
def test_failed_status_does_not_override_delivered(api_client, wa_settings):
    _outbound(status=DeliveryStatus.DELIVERED)

    _post_signed(api_client, _status_payload('wamid.OUT1', 'failed', errors=[{'title': 'x'}]))

    assert WhatsAppMessage.objects.get(meta_message_id='wamid.OUT1').status == DeliveryStatus.DELIVERED


@pytest.mark.django_db
def test_duplicate_status_event_creates_one_event(api_client, wa_settings):
    _outbound()

    _post_signed(api_client, _status_payload('wamid.OUT1', 'delivered'))
    _post_signed(api_client, _status_payload('wamid.OUT1', 'delivered'))

    assert WhatsAppStatusEvent.objects.filter(message__meta_message_id='wamid.OUT1').count() == 1


@pytest.mark.django_db
def test_status_for_unknown_message_is_ignored(api_client, wa_settings):
    response = _post_signed(api_client, _status_payload('wamid.NOPE', 'delivered'))

    assert response.status_code == 200
    assert not WhatsAppStatusEvent.objects.exists()


def test_phone_normalization_is_consistent():
    assert normalize_phone_number('15551234567') == '+15551234567'
    assert normalize_phone_number('+1 (555) 123-4567') == '+15551234567'
    assert normalize_phone_number('0123') is None
    assert normalize_phone_number('') is None
    assert normalize_phone_number(None) is None
