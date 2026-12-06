from django.conf import settings
from django.urls import reverse
from rest_framework import serializers

from .labels import COCO_LABELS, label_ko
from .models import Device, Event


def absolute(request, url):
    return request.build_absolute_uri(url) if request is not None else url


class DeviceSerializer(serializers.ModelSerializer):
    owner = serializers.CharField(source='owner.username', read_only=True)
    is_owner = serializers.SerializerMethodField()
    online = serializers.SerializerMethodField()

    class Meta:
        model = Device
        fields = ('id', 'name', 'owner', 'is_owner', 'mode', 'mode_changed', 'watch_labels', 'blur_person',
                  'online', 'last_seen', 'session')
        read_only_fields = ('id', 'name', 'mode_changed', 'last_seen', 'session')

    def get_is_owner(self, device):
        request = self.context.get('request')
        return bool(request) and device.owner_id == request.user.pk

    def get_online(self, device):
        return device.is_online()

    def validate_watch_labels(self, value):
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise serializers.ValidationError('물건 이름(영어 COCO 이름) 목록으로 보내야 합니다.')
        unknown = [v for v in value if v not in COCO_LABELS]
        if unknown:
            raise serializers.ValidationError('COCO 80종에 없는 이름: ' + ', '.join(unknown))
        return list(dict.fromkeys(value))   # 중복 제거 (순서 유지)

    def update(self, device, validated_data):
        mode = validated_data.pop('mode', None)
        device = super().update(device, validated_data)
        if mode is not None:
            device.set_mode(mode)
        return device


class HeartbeatSerializer(serializers.Serializer):
    """엣지 -> 서버 : 살아 있음 알림 (응답으로 기기 설정을 돌려줌)"""
    name = serializers.CharField(max_length=50)
    session = serializers.CharField(max_length=40)
    fps = serializers.FloatField(required=False, min_value=0)


class EventSerializer(serializers.ModelSerializer):
    device_name = serializers.CharField(source='device.name', read_only=True)
    kind_display = serializers.CharField(source='get_kind_display', read_only=True)
    mode_display = serializers.CharField(source='get_mode_display', read_only=True)
    label_ko = serializers.CharField(read_only=True)
    image_url = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = ('id', 'device', 'device_name', 'kind', 'kind_display', 'label', 'label_ko', 'track_id',
                  'title', 'created', 'seen_at', 'session', 'confidence', 'box', 'position', 'mode', 'mode_display',
                  'is_alert', 'checked',
                  'checked_at', 'image_url', 'thumbnail_url')
        read_only_fields = fields

    def get_image_url(self, event):
        return absolute(self.context.get('request'), reverse('event-image', args=[event.pk]))

    def get_thumbnail_url(self, event):
        name = 'event-thumbnail' if event.thumbnail else 'event-image'
        return absolute(self.context.get('request'), reverse(name, args=[event.pk]))


class EventCreateSerializer(serializers.ModelSerializer):
    """엣지 -> 서버 : 이벤트 게시 (multipart, image 필수)"""
    device = serializers.PrimaryKeyRelatedField(queryset=Device.objects.none())
    box = serializers.CharField(required=False, max_length=40)     # "x1,y1,x2,y2" (multipart 라서 문자열)

    class Meta:
        model = Event
        fields = ('device', 'kind', 'label', 'track_id', 'title', 'created', 'seen_at', 'session',
                  'confidence', 'box', 'image')
        extra_kwargs = {
            'created': {'required': False},
            'title': {'required': False},
            'session': {'required': False},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 본인 기기에만 올릴 수 있음 (다른 사람 기기 번호를 보내면 400)
        self.fields['device'].queryset = Device.objects.filter(owner=self.context['request'].user)

    def validate_label(self, value):
        if value not in COCO_LABELS:
            raise serializers.ValidationError('COCO 80종에 없는 물체 이름입니다.')
        return value

    def validate_track_id(self, value):
        if value < 1:
            raise serializers.ValidationError('track_id 는 1부터 시작합니다.')
        return value

    def validate_box(self, value):
        try:
            box = [int(v) for v in value.split(',')]
        except ValueError:
            raise serializers.ValidationError('x1,y1,x2,y2 정수 4개로 보내야 합니다.')
        if len(box) != 4 or min(box) < 0 or box[0] >= box[2] or box[1] >= box[3]:
            raise serializers.ValidationError('x1,y1,x2,y2 정수 4개로 보내야 합니다. (x1 < x2, y1 < y2)')
        return box

    def validate_image(self, image):
        if image.size > settings.MAX_UPLOAD_IMAGE_SIZE:
            limit_mb = settings.MAX_UPLOAD_IMAGE_SIZE // (1024 * 1024)
            raise serializers.ValidationError(f'이미지는 {limit_mb}MB 이하만 올릴 수 있습니다.')
        return image

    def create(self, validated_data):
        device = validated_data['device']
        kind = validated_data['kind']
        # F1: 외출 모드에서 물건이 사라지거나 사람이 나타나면 경보
        validated_data['mode'] = device.mode
        validated_data['is_alert'] = device.mode == Device.MODE_AWAY and (
            kind == Event.KIND_DISAPPEAR or validated_data['label'] == 'person')
        event = super().create(validated_data)
        event.make_thumbnail()
        device.touch(validated_data.get('session'))
        return event


class EventUpdateSerializer(serializers.ModelSerializer):
    """앱 -> 서버 : 경보 확인 처리 (checked 만 바꿀 수 있음)"""

    class Meta:
        model = Event
        fields = ('checked',)

    def update(self, event, validated_data):
        if validated_data.get('checked'):
            event.mark_checked()
        elif 'checked' in validated_data:
            event.checked = False
            event.checked_at = None
            event.save(update_fields=['checked', 'checked_at'])
        return event


def status_data(status, request):
    """device_status() 결과를 JSON 으로"""
    device = status['device']
    context = {'request': request}

    def obj(event):
        data = EventSerializer(event, context=context).data
        return {
            'label': event.label,
            'label_ko': label_ko(event.label),
            'track_id': event.track_id,
            'state': 'present' if event.kind == Event.KIND_APPEAR else 'gone',
            'since': data['created'],
            'seen_at': data['seen_at'],
            'event_id': event.pk,
            'is_alert': event.is_alert,
            'thumbnail_url': data['thumbnail_url'],
            'image_url': data['image_url'],
        }

    latest = status['latest_alert']
    return {
        'device': device.pk,
        'name': device.name,
        'mode': device.mode,
        'online': status['online'],
        'last_seen': DeviceSerializer(device, context=context).data['last_seen'],
        'present_count': status['present_count'],
        'gone_count': status['gone_count'],
        'alert_count': status['alert_count'],
        'latest_alert': EventSerializer(latest, context=context).data if latest else None,
        'objects': [obj(e) for e in status['objects']],
    }
