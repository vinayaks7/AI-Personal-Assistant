from rest_framework import serializers

from .models import Task


class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = [
            'id',
            'title',
            'description',
            'status',
            'priority',
            'scheduled_at',
            'due_at',
            'estimated_duration_minutes',
            'actual_duration_minutes',
            'recurrence_rule',
            'completed_at',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'completed_at', 'created_at', 'updated_at']

    def validate_recurrence_rule(self, value):
        value = value.strip()
        if value and not value.upper().startswith('FREQ='):
            raise serializers.ValidationError('Recurrence rule must be an RRULE string starting with FREQ=.')
        return value

    def validate(self, attrs):
        scheduled_at = attrs.get('scheduled_at', getattr(self.instance, 'scheduled_at', None))
        due_at = attrs.get('due_at', getattr(self.instance, 'due_at', None))
        if scheduled_at and due_at and due_at < scheduled_at:
            raise serializers.ValidationError({'due_at': 'Due time cannot be before scheduled time.'})
        return attrs
