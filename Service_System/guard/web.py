"""DeskGuard 웹 화면 (로그인한 사람만, 본인·공유받은 기기만)

/                     책상 현황 + 최근 감지 사진
/events/              감지 기록 (날짜·물건·종류·경보로 거르기, 20개씩)
/events/<id>/         감지 상세 (확인 처리, 삭제는 주인만)
/events/<id>/image/   사진 (비공개 저장소에서 권한 확인 후 내려줌)
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from rest_framework.exceptions import ValidationError

from .labels import LABEL_KO
from .models import Device, Event, device_status
from .views import filter_events, image_response, visible_events


@login_required
def home(request):
    devices = Device.visible_to(request.user).select_related('owner')
    return render(request, 'guard/home.html', {
        'statuses': [device_status(d) for d in devices],
        'recent': visible_events(request.user)[:12],
    })


@login_required
def event_list(request):
    events = visible_events(request.user)
    params = {k: v for k, v in request.GET.items() if k != 'page'}
    try:
        events = filter_events(events, params)
    except ValidationError as e:
        messages.error(request, '검색 조건이 올바르지 않습니다: ' + ', '.join(e.detail.keys()))
        events = events.none()
    page = Paginator(events, 20).get_page(request.GET.get('page'))
    labels = (visible_events(request.user).values_list('label', flat=True).distinct().order_by('label'))
    query = request.GET.copy()
    query.pop('page', None)
    return render(request, 'guard/event_list.html', {
        'page': page,
        'params': params,
        'query': query.urlencode(),
        'labels': [(label, LABEL_KO.get(label, label)) for label in labels],
    })


@login_required
def event_detail(request, pk):
    event = get_object_or_404(visible_events(request.user), pk=pk)
    return render(request, 'guard/event_detail.html', {
        'event': event,
        'can_edit': event.device.can_edit(request.user),
    })


@login_required
def event_image(request, pk, which='image'):
    return image_response(get_object_or_404(visible_events(request.user), pk=pk), which)


def _own_event(request, pk):
    return get_object_or_404(Event.objects.select_related('device'), pk=pk, device__owner=request.user)


@login_required
@require_POST
def event_check(request, pk):
    event = _own_event(request, pk)
    event.mark_checked()
    messages.success(request, f'{event.name_ko} 경보를 확인 처리했습니다.')
    return redirect('event_detail', pk=pk)


@login_required
@require_POST
def event_delete(request, pk):
    event = _own_event(request, pk)
    event.delete()
    messages.success(request, '감지 기록을 삭제했습니다.')
    return redirect('event_list')


@login_required
@require_POST
def device_mode(request, pk):
    device = get_object_or_404(Device, pk=pk, owner=request.user)
    mode = request.POST.get('mode')
    if mode in (Device.MODE_HOME, Device.MODE_AWAY):
        device.mode = mode
        device.save(update_fields=['mode'])
        messages.success(request, f'{device.name} : {device.get_mode_display()} 모드로 바꿨습니다.')
    return redirect('home')
