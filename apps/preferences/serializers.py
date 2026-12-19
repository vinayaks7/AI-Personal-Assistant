from rest_framework import serializers

from .models import UserPreference


class UserPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserPreference
        fields = [
            'id',
            'daily_report_time',
            'weekly_report_day',
            'weekly_report_time',
            'monthly_report_day',
            'monthly_report_time',
            'escalation_level',
            'preferred_interface',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
