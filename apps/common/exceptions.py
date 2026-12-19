import logging
from http import HTTPStatus

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def _error_body(code, message, details=None):
    return {'error': {'code': code, 'message': message, 'details': details}}


def custom_exception_handler(exc, context):
    """Wrap every API error in the envelope {"error": {"code", "message", "details"}}."""
    response = exception_handler(exc, context)

    if response is None:
        logger.exception('Unhandled API exception', exc_info=exc)
        return Response(
            _error_body('server_error', 'An unexpected error occurred.'),
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if response.status_code == status.HTTP_400_BAD_REQUEST:
        response.data = _error_body('validation_error', 'Invalid input.', response.data)
    else:
        code = HTTPStatus(response.status_code).phrase.lower().replace(' ', '_')
        message = response.data.get('detail', code) if isinstance(response.data, dict) else code
        response.data = _error_body(code, str(message))

    return response
