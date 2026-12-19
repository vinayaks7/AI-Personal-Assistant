import hashlib
import hmac
import json
import logging

from django.conf import settings
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseForbidden
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .services import process_webhook_payload

logger = logging.getLogger(__name__)


@csrf_exempt  # Meta cannot send CSRF tokens; authenticity is proven by the HMAC signature on POST.
@require_http_methods(['GET', 'POST'])
def whatsapp_webhook(request):
    if request.method == 'GET':
        return _verify_subscription(request)
    return _receive_event(request)


def _verify_subscription(request):
    mode = request.GET.get('hub.mode')
    supplied_token = request.GET.get('hub.verify_token', '')
    challenge = request.GET.get('hub.challenge')
    expected_token = settings.WHATSAPP_VERIFY_TOKEN

    token_matches = bool(expected_token) and hmac.compare_digest(
        supplied_token.encode(), expected_token.encode()
    )
    if mode != 'subscribe' or not challenge or not token_matches:
        logger.warning('WhatsApp webhook verification rejected')
        return HttpResponseForbidden('Verification failed.')
    return HttpResponse(challenge, content_type='text/plain')


def _signature_is_valid(body, header, app_secret):
    if not header.startswith('sha256='):
        return False
    expected = 'sha256=' + hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header)


def _receive_event(request):
    app_secret = settings.WHATSAPP_APP_SECRET
    if not app_secret:
        logger.error('WHATSAPP_APP_SECRET is not configured; webhook events cannot be verified')
        return HttpResponse('Webhook not configured.', status=503)

    signature = request.headers.get('X-Hub-Signature-256', '')
    if not _signature_is_valid(request.body, signature, app_secret):
        logger.warning('WhatsApp webhook rejected: invalid signature')
        return HttpResponseForbidden('Invalid signature.')

    try:
        payload = json.loads(request.body)
    except ValueError:
        logger.warning('WhatsApp webhook rejected: malformed JSON')
        return HttpResponseBadRequest('Malformed JSON.')
    if not isinstance(payload, dict):
        return HttpResponseBadRequest('Unexpected payload shape.')

    if payload.get('object') != 'whatsapp_business_account':
        logger.info('Ignoring webhook for object %s', payload.get('object'))
        return HttpResponse(status=200)

    process_webhook_payload(payload)
    return HttpResponse(status=200)
