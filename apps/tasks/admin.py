from django.contrib import admin

from .models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'status', 'priority', 'due_at')
    list_filter = ('status', 'priority')
    search_fields = ('title',)
    readonly_fields = ('id', 'completed_at', 'created_at', 'updated_at')
