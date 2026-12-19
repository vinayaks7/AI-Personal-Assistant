import logging
from datetime import datetime, timezone as dt_timezone

import requests
from django.conf import settings
from django.db import transaction

from apps.accounts.models import UserProfile
from apps.accounts.validators import normalize_phone_number
from apps.activity.models import ActivityType
from apps.activity.services import record_activity

from .models import STATUS_RANK, DeliveryStatus, MessageDirection, WhatsAppMessage, WhatsAppStatusEvent

logger = logging.getLogger(__name__)

GRAPH_BASE_URL = 'https://graph.facebook.com'
# (connect, read) seconds. Keeps the webhook and management command from hanging.
GRAPH_TIMEOUT = (5, 15)
MAX_TEXT_LENGTH = 4096
REQUIRED_SETTINGS = ('WHATSAPP_ACCESS_TOKEN', 'WHATSAPP_PHONE_NUMBER_ID', 'WHATSAPP_API_VERSION')
STATUS_MAP = {
    'sent': DeliveryStatus.SENT,
    'delivered': DeliveryStatus.DELIVERED,
    'read': DeliveryStatus.READ,
    'failed': DeliveryStatus.FAILED,
}


def missing_whatsapp_settings():
    return [name for name in REQUIRED_SETTINGS if not getattr(settings, name, '')]


def _result(ok, message_id=None, error=None):
    return {'ok': ok, 'message_id': message_id, 'error': error}


def _find_user_by_phone(phone_e164):
    if phone_e164 is None:
        return None
    profile = UserProfile.objects.select_related('user').filter(phone_number=phone_e164).first()
    return profile.user if profile else None


def _extract_graph_error(response):
    try:
        error = response.json().get('error', {})
    except (ValueError, AttributeError):
        return 'unreadable error body'
    return f"code {error.get('code', 'unknown')}: {error.get('message', 'no message')}"[:255]


def send_whatsapp_text_message(recipient_phone, message_text):
    """Send a text message via the Cloud API and return {'ok', 'message_id', 'error'}."""
    missing = missing_whatsapp_settings()
    if missing:
        logger.error('WhatsApp configuration missing: %s', ', '.join(missing))
        return _result(False, error=f"Missing configuration: {', '.join(missing)}")

    recipient = normalize_phone_number(recipient_phone)
    if recipient is None:
        return _result(False, error='Invalid recipient phone number.')

    text = (message_text or '').strip()
    if not text or len(text) > MAX_TEXT_LENGTH:
        return _result(False, error=f'Message must be 1 to {MAX_TEXT_LENGTH} characters.')

    url = (
        f'{GRAPH_BASE_URL}/{settings.WHATSAPP_API_VERSION}/'
        f'{settings.WHATSAPP_PHONE_NUMBER_ID}/messages'
    )
    headers = {'Authorization': f'Bearer {settings.WHATSAPP_ACCESS_TOKEN}'}
    payload = {
        'messaging_product': 'whatsapp',
        'recipient_type': 'individual',
        'to': recipient.lstrip('+'),
        'type': 'text',
        'text': {'body': text, 'preview_url': False},
    }

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=GRAPH_TIMEOUT)
    except requests.Timeout:
        logger.error('WhatsApp send timed out')
        return _result(False, error='Request to WhatsApp timed out.')
    except requests.RequestException as exc:
        logger.error('WhatsApp send failed with %s', type(exc).__name__)
        return _result(False, error='Network error while contacting WhatsApp.')

    if response.status_code >= 400:
        detail = _extract_graph_error(response)
        logger.error('WhatsApp API returned HTTP %s (%s)', response.status_code, detail)
        return _result(False, error=f'WhatsApp API error (HTTP {response.status_code}): {detail}')

    try:
        message_id = response.json()['messages'][0]['id']
    except (ValueError, KeyError, IndexError, TypeError):
        logger.error('WhatsApp API returned an unexpected response shape')
        return _result(False, error='Unexpected response from WhatsApp.')

    user = _find_user_by_phone(recipient)
    with transaction.atomic():
        message = WhatsAppMessage.objects.create(
            user=user,
            wa_id=recipient.lstrip('+'),
            meta_message_id=message_id,
            direction=MessageDirection.OUTBOUND,
            message_type='text',
            text=text,
            status=DeliveryStatus.ACCEPTED,
        )
        if user is not None:
            record_activity(
                user=user,
                activity_type=ActivityType.WHATSAPP_MESSAGE_SENT,
                description='WhatsApp message sent',
                metadata={'message_id': str(message.id)},
            )
    logger.info('WhatsApp text message accepted by API id=%s', message_id)
    return _result(True, message_id=message_id)


def record_inbound_message(*, wa_id, meta_message_id, message_type, text, message_timestamp):
    """Store an inbound message once. Returns (message, created)."""
    user = _find_user_by_phone(normalize_phone_number(wa_id))
    with transaction.atomic():
        message, created = WhatsAppMessage.objects.get_or_create(
            meta_message_id=meta_message_id,
            defaults={
                'user': user,
                'wa_id': wa_id,
                'direction': MessageDirection.INBOUND,
                'message_type': message_type,
                'text': text,
                'status': DeliveryStatus.RECEIVED,
                'message_timestamp': message_timestamp,
            },
        )
        if created and user is not None:
            record_activity(
                user=user,
                activity_type=ActivityType.WHATSAPP_MESSAGE_RECEIVED,
                description='WhatsApp message received',
                metadata={'message_id': str(message.id), 'type': message_type},
            )
    return message, created


def _advance_status(message, new_status, error_detail):
    if new_status == DeliveryStatus.FAILED:
        # A failure only applies before the message was confirmed as sent.
        if message.status in (DeliveryStatus.ACCEPTED, DeliveryStatus.SENT):
            message.status = DeliveryStatus.FAILED
            message.error_detail = error_detail
        return
    if STATUS_RANK[new_status] > STATUS_RANK.get(message.status, -1):
        message.status = new_status


def record_status_update(*, meta_message_id, status, event_timestamp, error_detail=''):
    """Record a delivery status once and advance the message forward. Returns (message, created)."""
    with transaction.atomic():
        try:
            message = WhatsAppMessage.objects.select_for_update().get(meta_message_id=meta_message_id)
        except WhatsAppMessage.DoesNotExist:
            logger.warning('Status update for unknown WhatsApp message id=%s', meta_message_id)
            return None, False
        if message.direction != MessageDirection.OUTBOUND:
            logger.warning('Status update for inbound WhatsApp message id=%s ignored', meta_message_id)
            return None, False

        _, created = WhatsAppStatusEvent.objects.get_or_create(
            message=message,
            status=status,
            event_timestamp=event_timestamp,
            defaults={'error_detail': error_detail},
        )
        if created:
            _advance_status(message, status, error_detail)
            message.save(update_fields=['status', 'error_detail', 'updated_at'])
    return message, created


def _parse_epoch(raw):
    try:
        return datetime.fromtimestamp(int(raw), tz=dt_timezone.utc)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _as_list(value):
    return value if isinstance(value, list) else []


def _as_dict(value):
    return value if isinstance(value, dict) else {}


def _handle_inbound(item):
    meta_message_id = item.get('id')
    wa_id = item.get('from')
    if not meta_message_id or not wa_id:
        logger.warning('Skipping inbound WhatsApp message without id or sender')
        return False

    message_type = str(item.get('type', 'unknown'))
    text = ''
    if message_type == 'text':
        text = str(_as_dict(item.get('text')).get('body', ''))

    _, created = record_inbound_message(
        wa_id=str(wa_id),
        meta_message_id=str(meta_message_id),
        message_type=message_type[:32],
        text=text,
        message_timestamp=_parse_epoch(item.get('timestamp')),
    )
    if not created:
        logger.info('Duplicate inbound WhatsApp event ignored id=%s', meta_message_id)
    return created


def _handle_status(item):
    meta_message_id = item.get('id')
    status = STATUS_MAP.get(item.get('status'))
    event_timestamp = _parse_epoch(item.get('timestamp'))
    if not meta_message_id or status is None or event_timestamp is None:
        logger.info('Ignoring unsupported WhatsApp status event')
        return False

    error_detail = ''
    if status == DeliveryStatus.FAILED:
        errors = _as_list(item.get('errors'))
        first = _as_dict(errors[0]) if errors else {}
        error_detail = str(first.get('title') or first.get('message') or 'failed')[:255]

    _, created = record_status_update(
        meta_message_id=str(meta_message_id),
        status=status,
        event_timestamp=event_timestamp,
        error_detail=error_detail,
    )
    return created


def process_webhook_payload(payload):
    """Apply message and status events from a webhook payload. Returns counts of new records."""
    counts = {'inbound_created': 0, 'statuses_created': 0}
    for entry in _as_list(payload.get('entry')):
        for change in _as_list(_as_dict(entry).get('changes')):
            change = _as_dict(change)
            if change.get('field') != 'messages':
                logger.info('Ignoring unsupported WhatsApp webhook field: %s', change.get('field'))
                continue
            value = _as_dict(change.get('value'))
            for item in _as_list(value.get('messages')):
                if _handle_inbound(_as_dict(item)):
                    counts['inbound_created'] += 1
            for item in _as_list(value.get('statuses')):
                if _handle_status(_as_dict(item)):
                    counts['statuses_created'] += 1
    return counts
