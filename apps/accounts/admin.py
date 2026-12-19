from django.contrib import admin

from .models import UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'display_name', 'timezone', 'phone_number')
    search_fields = ('user__username', 'phone_number')
    readonly_fields = ('id', 'created_at', 'updated_at')
