from django.urls import path

from .webhook import whatsapp_webhook

urlpatterns = [
    path('webhook/', whatsapp_webhook, name='whatsapp-webhook'),
]
