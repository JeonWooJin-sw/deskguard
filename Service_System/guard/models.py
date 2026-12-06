from io import BytesIO
from pathlib import PurePath

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone
from PIL import Image, ImageOps

from .labels import DEFAULT_WATCH_LABELS, label_ko
from .storage import private_storage

THUMBNAIL_WIDTH = 320


def thumbnail_crop(box, width, height, margin=0.35, min_width=240):
    """목록용 사진은 물건 주변만 (물건 크기의 35% 여유, 앱 목록 칸과 같은 4:3, 작은 물건도 가로 240px 이상)"""
    x1, y1, x2, y2 = box
    w = max((x2 - x1) * (1 + 2 * margin), (y2 - y1) * (1 + 2 * margin) * 4 / 3, min_width)
    w = min(4 * round(w / 4), width)            # 4의 배수로 해서 4:3 이 정확히 맞게
    h = min(w * 3 // 4, height)
    left = round(min(max((x1 + x2) / 2 - w / 2, 0), width - w))
    top = round(min(max((y1 + y2) / 2 - h / 2, 0), height - h))
    return left, top, left + w, top + h


def box_position(box, width, height):
    """사진을 가로·세로 3칸으로 나눠 물건이 있던 곳 : '왼쪽 아래', '가운데', '오른쪽' ..."""
    cx = (box[0] + box[2]) / 2 / width
    cy = (box[1] + box[3]) / 2 / height
    h = '왼쪽' if cx < 1 / 3 else '오른쪽' if cx > 2 / 3 else '가운데'
    v = '위' if cy < 1 / 3 else '아래' if cy > 2 / 3 else '가운데'
    if h == v == '가운데':
        return '가운데'
    if v == '가운데':
        return h
    return f'{h} {v}'


def default_watch_labels():
    return list(DEFAULT_WATCH_LABELS)


class Device(models.Model):
    """책상 카메라(엣지) 1대

    엣지가 5초마다 heartbeat 를 보내면 last_seen 이 갱신되고,
    응답으로 감시 모드·감시할 물건·사람 흐림 설정을 받아 간다 (F2 감시 설정 원격 반영).
    """
    MODE_HOME = 'home'
    MODE_AWAY = 'away'
    MODE_CHOICES = [(MODE_HOME, '재실'), (MODE_AWAY, '외출')]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='devices')
    name = models.CharField(max_length=50)
    mode = models.CharField(max_length=10, choices=MODE_CHOICES, default=MODE_HOME)
    mode_changed = models.DateTimeField(null=True, blank=True)   # 모드를 마지막으로 바꾼 시각 (앱: 14:05부터 감시 중)
    watch_labels = models.JSONField(default=default_watch_labels)
    blur_person = models.BooleanField(default=True)
    # F3: 사진을 같이 볼 수 있는 계정 (조회만 가능, 채점용 조회 계정도 여기에 넣음)
    viewers = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name='shared_devices')
    session = models.CharField(max_length=40, blank=True)   # 엣지를 켤 때마다 바뀌는 실행 번호
    last_seen = models.DateTimeField(null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']
        constraints = [
            models.UniqueConstraint(fields=['owner', 'name'], name='unique_device_name_per_owner'),
        ]

    def __str__(self):
        return self.name

    @classmethod
    def visible_to(cls, user):
        """user 가 볼 수 있는 기기 (본인 것 + 공유받은 것)"""
        return cls.objects.filter(models.Q(owner=user) | models.Q(viewers=user)).distinct()

    def can_edit(self, user):
        return user.is_authenticated and user.pk == self.owner_id

    def is_online(self, now=None):
        if self.last_seen is None:
            return False
        now = now or timezone.now()
        return (now - self.last_seen).total_seconds() <= settings.DESKGUARD_ONLINE_SECONDS

    def set_mode(self, mode):
        """감시 모드 바꾸기 (실제로 바뀐 경우에만 바꾼 시각을 남김)"""
        if mode != self.mode:
            self.mode = mode
            self.mode_changed = timezone.now()
            self.save(update_fields=['mode', 'mode_changed'])

    def touch(self, session=None):
        """heartbeat 나 이벤트를 받을 때 마지막 접속 시각 갱신"""
        fields = ['last_seen']
        self.last_seen = timezone.now()
        if session and session != self.session:
            self.session = session
            fields.append('session')
        self.save(update_fields=fields)


class Event(models.Model):
    """엣지가 보낸 감지 이벤트 1건 (물건 하나가 나타나거나 사라진 순간)"""
    KIND_APPEAR = 'appear'
    KIND_DISAPPEAR = 'disappear'
    KIND_CHOICES = [(KIND_APPEAR, '나타남'), (KIND_DISAPPEAR, '사라짐')]

    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name='events')
    kind = models.CharField(max_length=10, choices=KIND_CHOICES)
    label = models.CharField(max_length=30)                 # COCO 이름 (cell phone)
    track_id = models.PositiveIntegerField()                # 같은 종류 안에서 물건 번호 (#2)
    title = models.CharField(max_length=200, blank=True)
    image = models.ImageField(upload_to='events/%Y/%m/%d/', storage=private_storage)
    thumbnail = models.ImageField(upload_to='thumbs/%Y/%m/%d/', storage=private_storage, blank=True)
    created = models.DateTimeField(default=timezone.now, db_index=True)   # 엣지가 판단한 시각
    seen_at = models.DateTimeField(null=True, blank=True)   # 사라짐: 마지막으로 보인 시각
    session = models.CharField(max_length=40, blank=True)
    confidence = models.FloatField(null=True, blank=True)
    box = models.JSONField(null=True, blank=True)           # 사진 속 물건 위치 [x1, y1, x2, y2]
    position = models.CharField(max_length=20, blank=True)  # '왼쪽 아래' (사진을 9칸으로 나눈 위치)
    mode = models.CharField(max_length=10, choices=Device.MODE_CHOICES, default=Device.MODE_HOME)  # 그때의 감시 모드
    is_alert = models.BooleanField(default=False)           # F1: 외출 모드에서 생긴 경보
    checked = models.BooleanField(default=False)
    checked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created', '-id']

    def __str__(self):
        return self.title or self.default_title()

    def default_title(self):
        return f'{self.label} #{self.track_id} {self.get_kind_display()}'

    @property
    def label_ko(self):
        return label_ko(self.label)

    @property
    def name_ko(self):
        """'휴대폰 #2'"""
        return f'{self.label_ko} #{self.track_id}'

    def save(self, *args, **kwargs):
        if not self.title:
            self.title = self.default_title()
        super().save(*args, **kwargs)

    def make_thumbnail(self):
        """목록용 작은 사진 (가로 320px). 앱 목록이 원본 사진을 받지 않게 서버에서 만든다
        엣지가 물건 위치(box)를 보냈으면 그 주변만 잘라서 목록에서도 어떤 물건인지 보이게 한다"""
        with self.image.open('rb') as f:
            img = ImageOps.exif_transpose(Image.open(f)).convert('RGB')
        fields = ['thumbnail']
        if self.box:
            self.position = box_position(self.box, img.width, img.height)
            img = img.crop(thumbnail_crop(self.box, img.width, img.height))
            fields.append('position')
        if img.width > THUMBNAIL_WIDTH:
            img = img.resize((THUMBNAIL_WIDTH, max(1, round(img.height * THUMBNAIL_WIDTH / img.width))),
                             Image.Resampling.LANCZOS)
        buffer = BytesIO()
        img.save(buffer, 'JPEG', quality=80)
        name = PurePath(self.image.name).stem + '_thumb.jpg'
        self.thumbnail.save(name, ContentFile(buffer.getvalue()), save=False)
        self.save(update_fields=fields)

    def mark_checked(self):
        if not self.checked:
            self.checked = True
            self.checked_at = timezone.now()
            self.save(update_fields=['checked', 'checked_at'])


@receiver(post_delete, sender=Event)
def delete_event_files(sender, instance, **kwargs):
    # 이벤트를 지우면 비공개 폴더의 사진과 썸네일도 같이 지움
    for field in (instance.image, instance.thumbnail):
        if field:
            field.delete(save=False)


def device_status(device):
    """책상 위 물건 현황 (대시보드)

    지금 켜져 있는 엣지 실행(session)의 이벤트만 보고, 물건(label + track_id)마다
    가장 마지막 이벤트가 '나타남'이면 있음, '사라짐'이면 사라짐으로 본다.
    사람(person)은 물건이 아니라서 목록에서 뺀다.
    """
    events = (Event.objects.filter(device=device, session=device.session)
              .exclude(label='person').order_by('created', 'id'))
    latest = {}
    for event in events:
        latest[(event.label, event.track_id)] = event
    objects = sorted(latest.values(), key=lambda e: (e.kind != Event.KIND_DISAPPEAR, e.label, e.track_id))
    alerts = Event.objects.filter(device=device, is_alert=True, checked=False)
    return {
        'device': device,
        'online': device.is_online(),
        'objects': objects,
        'present_count': sum(1 for e in objects if e.kind == Event.KIND_APPEAR),
        'gone_count': sum(1 for e in objects if e.kind == Event.KIND_DISAPPEAR),
        'alert_count': alerts.count(),
        'latest_alert': alerts.first(),
    }
