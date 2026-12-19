from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.common.models import TimestampedModel, UUIDPrimaryKeyModel


class TaskStatus(models.TextChoices):
    TODO = 'todo', 'To do'
    IN_PROGRESS = 'in_progress', 'In progress'
    DONE = 'done', 'Done'
    CANCELLED = 'cancelled', 'Cancelled'


class TaskPriority(models.TextChoices):
    LOW = 'low', 'Low'
    MEDIUM = 'medium', 'Medium'
    HIGH = 'high', 'High'
    URGENT = 'urgent', 'Urgent'


class Task(UUIDPrimaryKeyModel, TimestampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='tasks',
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=TaskStatus.choices, default=TaskStatus.TODO)
    priority = models.CharField(max_length=16, choices=TaskPriority.choices, default=TaskPriority.MEDIUM)
    scheduled_at = models.DateTimeField(null=True, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    # PositiveIntegerField already enforces a non-negative value at the database level.
    estimated_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    actual_duration_minutes = models.PositiveIntegerField(null=True, blank=True)
    # RFC 5545 RRULE body, e.g. FREQ=DAILY.
    recurrence_rule = models.CharField(max_length=255, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'status'], name='task_user_status_idx'),
            models.Index(fields=['user', 'due_at'], name='task_user_due_idx'),
            models.Index(fields=['user', 'scheduled_at'], name='task_user_scheduled_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                name='task_done_requires_completed_at',
                condition=~Q(status='done') | Q(completed_at__isnull=False),
            ),
            models.CheckConstraint(
                name='task_due_not_before_scheduled',
                condition=(
                    Q(due_at__isnull=True)
                    | Q(scheduled_at__isnull=True)
                    | Q(due_at__gte=F('scheduled_at'))
                ),
            ),
        ]

    def __str__(self):
        return self.title
