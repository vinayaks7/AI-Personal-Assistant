import django_filters

from .models import Task


class TaskFilter(django_filters.FilterSet):
    due_after = django_filters.IsoDateTimeFilter(field_name='due_at', lookup_expr='gte')
    due_before = django_filters.IsoDateTimeFilter(field_name='due_at', lookup_expr='lte')
    scheduled_after = django_filters.IsoDateTimeFilter(field_name='scheduled_at', lookup_expr='gte')
    scheduled_before = django_filters.IsoDateTimeFilter(field_name='scheduled_at', lookup_expr='lte')

    class Meta:
        model = Task
        fields = ['status', 'priority']
