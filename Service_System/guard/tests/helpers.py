import io
import shutil
import tempfile
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from PIL import Image

from guard.models import Device, Event

FAST_HASHER = ['django.contrib.auth.hashers.MD5PasswordHasher']
PASSWORD = 'pw-0399'


def jpeg(name='frame.jpg', size=(960, 540), color=(255, 148, 0)):
    buffer = io.BytesIO()
    Image.new('RGB', size, color).save(buffer, 'JPEG')
    return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/jpeg')


class TempMediaMixin:
    """테스트에서 올린 사진이 실제 폴더에 쌓이지 않도록 임시 폴더 사용"""

    @classmethod
    def setUpClass(cls):
        cls._media = tempfile.mkdtemp()
        cls._private = tempfile.mkdtemp()
        cls._override = override_settings(MEDIA_ROOT=cls._media, PRIVATE_MEDIA_ROOT=cls._private,
                                          PASSWORD_HASHERS=FAST_HASHER)
        cls._override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._override.disable()
        shutil.rmtree(cls._media, ignore_errors=True)
        shutil.rmtree(cls._private, ignore_errors=True)


class DataMixin:
    """주인(woojin0399), 조회용 계정(viewer0399), 상관없는 사람(stranger)과 책상 카메라 1대"""

    def setUp(self):
        super().setUp()
        self.owner = User.objects.create_user('woojin0399', password=PASSWORD)
        self.viewer = User.objects.create_user('viewer0399', password=PASSWORD)
        self.stranger = User.objects.create_user('stranger', password=PASSWORD)
        self.device = Device.objects.create(owner=self.owner, name='desk-0399', session='run-1')
        self.device.viewers.add(self.viewer)

    def event(self, label='cell phone', kind=Event.KIND_APPEAR, track_id=1, device=None, minutes_ago=0,
              thumbnail=True, **kwargs):
        kwargs.setdefault('session', (device or self.device).session)
        event = Event.objects.create(device=device or self.device, kind=kind, label=label, track_id=track_id,
                                     image=jpeg(), created=timezone.now() - timedelta(minutes=minutes_ago),
                                     **kwargs)
        if thumbnail:
            event.make_thumbnail()
        return event
