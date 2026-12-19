from django.contrib import admin

from .models import UserPreference


@admin.register(UserPreference)
class UserPreferenceAdmin(admin.ModelAdmin):
    list_display = ('user', 'daily_report_time', 'weekly_report_day', 'escalation_level')
    readonly_fields = ('id', 'created_at', 'updated_at')
