from django.urls import path

from .views import UserPreferenceView

urlpatterns = [
    path('preferences/', UserPreferenceView.as_view(), name='preferences'),
]
