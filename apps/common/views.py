import logging

from django.db import DatabaseError, connection
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class HealthSerializer(serializers.Serializer):
    status = serializers.CharField()
    database = serializers.CharField()


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(auth=[], responses={200: HealthSerializer, 503: HealthSerializer})
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
            payload, http_status = {'status': 'ok', 'database': 'ok'}, status.HTTP_200_OK
        except DatabaseError:
            logger.exception('Health check database probe failed')
            payload = {'status': 'degraded', 'database': 'unavailable'}
            http_status = status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(payload, status=http_status)
