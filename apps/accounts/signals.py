from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from . import services


@receiver(post_save, sender=settings.AUTH_USER_MODEL, dispatch_uid='accounts_create_user_defaults')
def create_user_defaults(sender, instance, created, raw=False, **kwargs):
    if created and not raw:
        services.ensure_user_defaults(instance)
