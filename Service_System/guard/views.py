from datetime import date

from django.http import FileResponse, Http404
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from .labels import COCO_LABELS
from .models import Device, Event, device_status
from .permissions import IsDeviceOwnerOrReadOnly
from .serializers import (DeviceSerializer, EventCreateSerializer, EventSerializer, EventUpdateSerializer,
                          HeartbeatSerializer, status_data)

TRUE_VALUES = ('1', 'true', 'yes')
FALSE_VALUES = ('0', 'false', 'no')


def visible_events(user):
    return Event.objects.filter(device__in=Device.visible_to(user)).select_related('device')


def _flag(name, value):
    value = value.lower()
    if value in TRUE_VALUES:
        return True
    if value in FALSE_VALUES:
        return False
    raise ValidationError({name: '1 또는 0 으로 보내야 합니다.'})


def _number(name, value):
    try:
        number = int(value)
    except ValueError:
        raise ValidationError({name: '숫자로 보내야 합니다.'})
    if number < 0:
        raise ValidationError({name: '0 이상이어야 합니다.'})
    return number


def filter_events(queryset, params):
    """이벤트 목록 조건 (API 와 웹 목록이 같이 씀)

    device=기기 번호, date=YYYY-MM-DD, label=COCO 이름, kind=appear|disappear,
    alert=1|0, checked=1|0, track=물건 번호, after=이 번호보다 새 이벤트만 (앱의 새 경보 확인용)
    """
    if params.get('device'):
        queryset = queryset.filter(device_id=_number('device', params['device']))
    if params.get('date'):
        try:
            queryset = queryset.filter(created__date=date.fromisoformat(params['date']))
        except ValueError:
            raise ValidationError({'date': 'YYYY-MM-DD 형식으로 보내야 합니다.'})
    if params.get('label'):
        if params['label'] not in COCO_LABELS:
            raise ValidationError({'label': 'COCO 80종에 없는 물체 이름입니다.'})
        queryset = queryset.filter(label=params['label'])
    if params.get('kind'):
        if params['kind'] not in (Event.KIND_APPEAR, Event.KIND_DISAPPEAR):
            raise ValidationError({'kind': 'appear 또는 disappear 로 보내야 합니다.'})
        queryset = queryset.filter(kind=params['kind'])
    if params.get('alert'):
        queryset = queryset.filter(is_alert=_flag('alert', params['alert']))
    if params.get('checked'):
        queryset = queryset.filter(checked=_flag('checked', params['checked']))
    if params.get('track'):
        queryset = queryset.filter(track_id=_number('track', params['track']))
    if params.get('after'):
        queryset = queryset.filter(id__gt=_number('after', params['after']))
    return queryset


def image_response(event, which):
    """비공개 저장소의 사진을 내려줌 (권한 확인은 부르는 쪽에서 함)"""
    field = event.thumbnail if which == 'thumbnail' and event.thumbnail else event.image
    try:
        response = FileResponse(field.open('rb'), content_type='image/jpeg')
    except FileNotFoundError:
        raise Http404('사진 파일이 없습니다.')
    response['Cache-Control'] = 'private, max-age=3600'
    return response


class EventPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'size'
    max_page_size = 100


class DeviceViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin,
                    viewsets.GenericViewSet):
    """책상 카메라 목록·설정

    GET   /api_root/devices/               볼 수 있는 기기 목록
    GET   /api_root/devices/{id}/          기기 설정 (감시 모드, 감시할 물건, 사람 흐림)
    PATCH /api_root/devices/{id}/          설정 바꾸기 (주인만) - F2 감시 설정 원격 반영
    GET   /api_root/devices/{id}/status/   책상 위 물건 현황
    POST  /api_root/devices/heartbeat/     엣지가 5초마다 보냄 -> 응답으로 설정을 받아 감
    """
    serializer_class = DeviceSerializer
    permission_classes = [permissions.IsAuthenticated, IsDeviceOwnerOrReadOnly]
    http_method_names = ['get', 'patch', 'post', 'head', 'options']

    def get_queryset(self):
        return Device.visible_to(self.request.user).select_related('owner')

    @action(detail=False, methods=['post'])
    def heartbeat(self, request):
        serializer = HeartbeatSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        device, created = Device.objects.get_or_create(owner=request.user, name=serializer.validated_data['name'])
        device.touch(serializer.validated_data['session'])
        data = DeviceSerializer(device, context={'request': request}).data
        return Response(data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=True, methods=['get'])
    def status(self, request, pk=None):
        return Response(status_data(device_status(self.get_object()), request))


class EventViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                   mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """감지 이벤트 (사진 포함)

    GET    /api_root/events/?date=&label=&kind=&alert=&checked=&track=&after=&page=
    POST   /api_root/events/                  엣지가 이벤트 게시 (multipart, 본인 기기만)
    GET    /api_root/events/{id}/
    PATCH  /api_root/events/{id}/             경보 확인 {"checked": true} (주인만)
    DELETE /api_root/events/{id}/             (주인만)
    GET    /api_root/events/{id}/image/       원본 사진 (본인·공유받은 사람만)
    GET    /api_root/events/{id}/thumbnail/   목록용 작은 사진
    """
    permission_classes = [permissions.IsAuthenticated, IsDeviceOwnerOrReadOnly]
    pagination_class = EventPagination
    http_method_names = ['get', 'post', 'patch', 'delete', 'head', 'options']

    def get_queryset(self):
        queryset = visible_events(self.request.user)
        if self.action == 'list':
            queryset = filter_events(queryset, self.request.query_params)
        return queryset

    def get_serializer_class(self):
        if self.action == 'create':
            return EventCreateSerializer
        if self.action == 'partial_update':
            return EventUpdateSerializer
        return EventSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        event = serializer.save()
        data = EventSerializer(event, context=self.get_serializer_context()).data
        return Response(data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        event = self.get_object()
        serializer = self.get_serializer(event, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(EventSerializer(event, context=self.get_serializer_context()).data)

    @action(detail=True, methods=['get'])
    def image(self, request, pk=None):
        return image_response(self.get_object(), 'image')

    @action(detail=True, methods=['get'])
    def thumbnail(self, request, pk=None):
        return image_response(self.get_object(), 'thumbnail')
