import os
from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from guard.labels import COCO_LABELS, DEFAULT_WATCH_LABELS, label_ko
from guard.models import Device, Event, box_position, device_status, thumbnail_crop
from guard.storage import private_storage

from .helpers import DataMixin, TempMediaMixin, jpeg


class ThumbnailMathTests(TestCase):

    def test_crop_keeps_margin_and_4_3(self):
        left, top, right, bottom = thumbnail_crop([400, 200, 600, 350], 960, 540)
        self.assertEqual((right - left) * 3, (bottom - top) * 4)          # 4:3
        self.assertTrue(left < 400 and right > 600 and top < 200 and bottom > 350)

    def test_small_object_gets_minimum_width(self):
        self.assertEqual(thumbnail_crop([470, 260, 490, 280], 960, 540), (360, 180, 600, 360))

    def test_crop_stays_inside_picture(self):
        self.assertEqual(thumbnail_crop([0, 0, 100, 100], 960, 540)[:2], (0, 0))
        left, top, right, bottom = thumbnail_crop([900, 500, 960, 540], 960, 540)
        self.assertEqual((right, bottom), (960, 540))
        self.assertEqual(thumbnail_crop([0, 0, 960, 540], 960, 540), (0, 0, 960, 540))   # 화면 전체

    def test_position_9_cells(self):
        self.assertEqual(box_position([10, 400, 100, 500], 960, 540), '왼쪽 아래')
        self.assertEqual(box_position([430, 220, 530, 320], 960, 540), '가운데')
        self.assertEqual(box_position([800, 220, 900, 320], 960, 540), '오른쪽')
        self.assertEqual(box_position([430, 10, 530, 100], 960, 540), '가운데 위')


class LabelTests(TestCase):

    def test_80_labels_with_korean(self):
        self.assertEqual(len(COCO_LABELS), 80)
        self.assertEqual(label_ko('cell phone'), '휴대폰')
        self.assertEqual(label_ko('unknown thing'), 'unknown thing')
        self.assertTrue(set(DEFAULT_WATCH_LABELS) <= set(COCO_LABELS))


class DeviceModelTests(DataMixin, TempMediaMixin, TestCase):

    def test_default_settings(self):
        device = Device.objects.create(owner=self.stranger, name='new')
        self.assertEqual(device.mode, Device.MODE_HOME)
        self.assertEqual(device.watch_labels, DEFAULT_WATCH_LABELS)
        self.assertTrue(device.blur_person)
        self.assertEqual(str(device), 'new')

    def test_visible_to_owner_and_viewer_only(self):
        self.assertEqual(list(Device.visible_to(self.owner)), [self.device])
        self.assertEqual(list(Device.visible_to(self.viewer)), [self.device])
        self.assertEqual(list(Device.visible_to(self.stranger)), [])

    def test_set_mode_records_time_only_on_change(self):
        self.device.set_mode(Device.MODE_HOME)
        self.assertIsNone(self.device.mode_changed)
        self.device.set_mode(Device.MODE_AWAY)
        self.device.refresh_from_db()
        self.assertEqual(self.device.mode, Device.MODE_AWAY)
        self.assertIsNotNone(self.device.mode_changed)

    def test_only_owner_can_edit(self):
        self.assertTrue(self.device.can_edit(self.owner))
        self.assertFalse(self.device.can_edit(self.viewer))

    @override_settings(DESKGUARD_ONLINE_SECONDS=20)
    def test_online_when_heartbeat_recent(self):
        self.assertFalse(self.device.is_online())
        now = timezone.now()
        self.device.last_seen = now - timedelta(seconds=10)
        self.assertTrue(self.device.is_online(now))
        self.device.last_seen = now - timedelta(seconds=30)
        self.assertFalse(self.device.is_online(now))

    def test_touch_updates_last_seen_and_session(self):
        self.device.touch('run-2')
        self.device.refresh_from_db()
        self.assertEqual(self.device.session, 'run-2')
        self.assertIsNotNone(self.device.last_seen)
        self.device.touch()            # session 없이 오면 그대로
        self.device.refresh_from_db()
        self.assertEqual(self.device.session, 'run-2')


class EventModelTests(DataMixin, TempMediaMixin, TestCase):

    def test_default_title_and_korean_name(self):
        event = self.event(label='cell phone', track_id=2, kind=Event.KIND_DISAPPEAR)
        self.assertEqual(event.title, 'cell phone #2 사라짐')
        self.assertEqual(str(event), 'cell phone #2 사라짐')
        self.assertEqual(event.label_ko, '휴대폰')
        self.assertEqual(event.name_ko, '휴대폰 #2')

    def test_title_from_edge_is_kept(self):
        event = self.event(title='cup #1 나타남 (0399)')
        self.assertEqual(event.title, 'cup #1 나타남 (0399)')

    def test_image_saved_in_private_folder(self):
        event = self.event()
        self.assertTrue(event.image.path.startswith(os.path.abspath(self._private)))
        self.assertFalse(event.image.path.startswith(os.path.abspath(self._media)))
        self.assertEqual(private_storage.url(event.image.name), '')   # 공개 주소 없음

    def test_thumbnail_is_320_wide(self):
        event = self.event()
        with Image.open(event.thumbnail.path) as thumb:
            self.assertEqual(thumb.size, (320, 180))

    def test_thumbnail_cropped_around_box(self):
        event = self.event(box=[400, 200, 600, 350])
        event.refresh_from_db()
        self.assertEqual(event.position, '가운데')
        with Image.open(event.thumbnail.path) as thumb:
            self.assertEqual(thumb.size, (320, 240))                    # 물건 주변만 4:3

    def test_small_image_thumbnail_keeps_size(self):
        event = Event.objects.create(device=self.device, kind='appear', label='cup', track_id=1,
                                     image=jpeg(size=(200, 100)))
        event.make_thumbnail()
        with Image.open(event.thumbnail.path) as thumb:
            self.assertEqual(thumb.size, (200, 100))

    def test_mark_checked_once(self):
        event = self.event(is_alert=True)
        event.mark_checked()
        first = event.checked_at
        event.mark_checked()
        self.assertTrue(event.checked)
        self.assertEqual(event.checked_at, first)

    def test_delete_removes_files(self):
        event = self.event()
        paths = [event.image.path, event.thumbnail.path]
        event.delete()
        self.assertFalse(any(os.path.exists(p) for p in paths))

    def test_delete_without_thumbnail(self):
        event = self.event(thumbnail=False)
        path = event.image.path
        event.delete()
        self.assertFalse(os.path.exists(path))


class DeviceStatusTests(DataMixin, TempMediaMixin, TestCase):

    def test_latest_event_per_object_in_current_session(self):
        self.event('cell phone', track_id=2, minutes_ago=5)
        gone = self.event('cell phone', Event.KIND_DISAPPEAR, track_id=2, minutes_ago=1, is_alert=True)
        cup = self.event('cup', track_id=1, minutes_ago=4)
        self.event('person', track_id=1, minutes_ago=2)                         # 사람은 물건 목록에서 뺌
        self.event('book', track_id=1, minutes_ago=3, session='old-run')        # 이전 실행은 무시

        status = device_status(self.device)

        self.assertEqual(status['objects'], [gone, cup])     # 사라진 물건이 먼저
        self.assertEqual(status['present_count'], 1)
        self.assertEqual(status['gone_count'], 1)
        self.assertEqual(status['alert_count'], 1)
        self.assertEqual(status['latest_alert'], gone)
        self.assertFalse(status['online'])

    def test_no_alert(self):
        status = device_status(self.device)
        self.assertEqual(status['objects'], [])
        self.assertIsNone(status['latest_alert'])
