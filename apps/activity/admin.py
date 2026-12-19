from django.contrib import admin

from .models import ActivityLog


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ('activity_type', 'user', 'task', 'created_at')
    list_filter = ('activity_type',)
    search_fields = ('description',)
    readonly_fields = ('id', 'created_at')
