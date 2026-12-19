from django.conf import settings
from django.db import models

from apps.common.models import UUIDPrimaryKeyModel


class ActivityType(models.TextChoices):
    PROFILE_UPDATED = 'profile_updated', 'Profile updated'
    PREFERENCES_UPDATED = 'preferences_updated', 'Preferences updated'
    TASK_CREATED = 'task_created', 'Task created'
    TASK_UPDATED = 'task_updated', 'Task updated'
    TASK_COMPLETED = 'task_completed', 'Task completed'
    TASK_REOPENED = 'task_reopened', 'Task reopened'
    TASK_DELETED = 'task_deleted', 'Task deleted'
    WHATSAPP_MESSAGE_RECEIVED = 'whatsapp_message_received', 'WhatsApp message received'
    WHATSAPP_MESSAGE_SENT = 'whatsapp_message_sent', 'WhatsApp message sent'


class ActivityLog(UUIDPrimaryKeyModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='activity_logs',
    )
    task = models.ForeignKey(
        'tasks.Task',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='activity_logs',
    )
    activity_type = models.CharField(max_length=40, choices=ActivityType.choices)
    description = models.CharField(max_length=255, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at'], name='activity_user_created_idx'),
            models.Index(fields=['user', 'activity_type'], name='activity_user_type_idx'),
        ]

    def __str__(self):
        return f'{self.activity_type} ({self.user_id})'
