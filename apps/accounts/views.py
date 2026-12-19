from rest_framework import generics

from . import services
from .serializers import UserProfileSerializer


class UserProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    http_method_names = ['get', 'put', 'head', 'options']

    def get_object(self):
        return services.ensure_profile(self.request.user)

    def perform_update(self, serializer):
        serializer.instance = services.update_profile(serializer.instance, serializer.validated_data)
