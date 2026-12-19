from django.contrib import admin

from .models import WhatsAppMessage, WhatsAppStatusEvent


class WhatsAppStatusEventInline(admin.TabularInline):
    model = WhatsAppStatusEvent
    extra = 0
    readonly_fields = ('status', 'event_timestamp', 'error_detail', 'created_at')
    can_delete = False


@admin.register(WhatsAppMessage)
class WhatsAppMessageAdmin(admin.ModelAdmin):
    list_display = ('meta_message_id', 'direction', 'wa_id', 'status', 'user', 'created_at')
    list_filter = ('direction', 'status', 'message_type')
    search_fields = ('meta_message_id', 'wa_id')
    readonly_fields = ('id', 'created_at', 'updated_at')
    inlines = [WhatsAppStatusEventInline]
