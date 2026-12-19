from rest_framework import generics

from . import services
from .serializers import UserPreferenceSerializer


class UserPreferenceView(generics.RetrieveUpdateAPIView):
    serializer_class = UserPreferenceSerializer
    http_method_names = ['get', 'put', 'head', 'options']

    def get_object(self):
        return services.ensure_preferences(self.request.user)

    def perform_update(self, serializer):
        serializer.instance = services.update_preferences(serializer.instance, serializer.validated_data)
