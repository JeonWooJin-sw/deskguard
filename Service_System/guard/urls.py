from django.urls import path

from . import web

urlpatterns = [
    path('', web.home, name='home'),
    path('events/', web.event_list, name='event_list'),
    path('events/<int:pk>/', web.event_detail, name='event_detail'),
    path('events/<int:pk>/image/', web.event_image, name='event_web_image'),
    path('events/<int:pk>/thumbnail/', web.event_image, {'which': 'thumbnail'}, name='event_web_thumbnail'),
    path('events/<int:pk>/check/', web.event_check, name='event_check'),
    path('events/<int:pk>/delete/', web.event_delete, name='event_delete'),
    path('devices/<int:pk>/mode/', web.device_mode, name='device_mode'),
]
