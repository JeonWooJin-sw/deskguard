from django.contrib import admin

from .models import Device, Event


@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'owner', 'mode', 'blur_person', 'last_seen', 'session')
    list_display_links = ('id', 'name')
    filter_horizontal = ('viewers',)


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'device', 'kind', 'label', 'track_id', 'created', 'is_alert', 'checked')
    list_display_links = ('id', 'title')
    list_filter = ('kind', 'is_alert', 'checked', 'device')
    search_fields = ('title', 'label')
    readonly_fields = ('image', 'thumbnail')
