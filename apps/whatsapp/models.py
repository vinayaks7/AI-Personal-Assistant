from django.conf import settings
from django.db import models

from apps.common.models import TimestampedModel, UUIDPrimaryKeyModel


class MessageDirection(models.TextChoices):
    INBOUND = 'inbound', 'Inbound'
    OUTBOUND = 'outbound', 'Outbound'


class DeliveryStatus(models.TextChoices):
    RECEIVED = 'received', 'Received'
    ACCEPTED = 'accepted', 'Accepted by API'
    SENT = 'sent', 'Sent'
    DELIVERED = 'delivered', 'Delivered'
    READ = 'read', 'Read'
    FAILED = 'failed', 'Failed'


# Forward-only order. Webhooks can arrive out of order, so lower ranks never overwrite higher ones.
STATUS_RANK = {
    DeliveryStatus.ACCEPTED: 0,
    DeliveryStatus.SENT: 1,
    DeliveryStatus.DELIVERED: 2,
    DeliveryStatus.READ: 3,
}


class WhatsAppMessage(UUIDPrimaryKeyModel, TimestampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='whatsapp_messages',
    )
    # Digits only, as Meta sends them (no leading +).
    wa_id = models.CharField(max_length=32)
    meta_message_id = models.CharField(max_length=128, unique=True)
    direction = models.CharField(max_length=16, choices=MessageDirection.choices)
    # Free text so future types (image, audio, document) need no migration.
    message_type = models.CharField(max_length=32, default='text')
    text = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=DeliveryStatus.choices, default=DeliveryStatus.RECEIVED)
    error_detail = models.CharField(max_length=255, blank=True)
    message_timestamp = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at'], name='wa_msg_user_created_idx'),
            models.Index(fields=['direction', 'status'], name='wa_msg_dir_status_idx'),
            models.Index(fields=['wa_id'], name='wa_msg_wa_id_idx'),
        ]

    def __str__(self):
        return f'{self.direction} {self.meta_message_id}'


class WhatsAppStatusEvent(UUIDPrimaryKeyModel):
    message = models.ForeignKey(
        WhatsAppMessage,
        on_delete=models.CASCADE,
        related_name='status_events',
    )
    status = models.CharField(max_length=16, choices=DeliveryStatus.choices)
    event_timestamp = models.DateTimeField()
    error_detail = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['event_timestamp']
        constraints = [
            models.UniqueConstraint(
                fields=['message', 'status', 'event_timestamp'],
                name='wa_status_event_unique',
            ),
        ]

    def __str__(self):
        return f'{self.message_id} {self.status}'
