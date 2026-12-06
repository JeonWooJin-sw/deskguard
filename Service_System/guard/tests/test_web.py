from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from guard.models import Device, Event

from .helpers import DataMixin, PASSWORD, TempMediaMixin


class WebBase(DataMixin, TempMediaMixin, TestCase):

    def login(self, user):
        self.client.login(username=user.username, password=PASSWORD)


class LoginTests(WebBase):

    def test_pages_require_login(self):
        event = self.event()
        for name, args in (('home', []), ('event_list', []), ('event_detail', [event.pk]),
                           ('event_web_image', [event.pk]), ('event_web_thumbnail', [event.pk])):
            url = reverse(name, args=args)
            response = self.client.get(url)
            self.assertRedirects(response, f'/accounts/login/?next={url}', fetch_redirect_response=False)

    def test_login_page_and_login(self):
        response = self.client.get(reverse('login'))
        self.assertContains(response, '비밀번호')
        response = self.client.post(reverse('login'), {'username': 'woojin0399', 'password': PASSWORD})
        self.assertRedirects(response, reverse('home'), fetch_redirect_response=False)

    def test_wrong_password_message(self):
        response = self.client.post(reverse('login'), {'username': 'woojin0399', 'password': 'nope'})
        self.assertContains(response, '맞지 않습니다')

    def test_logout(self):
        self.login(self.owner)
        response = self.client.post(reverse('logout'))
        self.assertRedirects(response, reverse('login'), fetch_redirect_response=False)


class HomeTests(WebBase):

    def test_owner_sees_status_and_mode_buttons(self):
        self.event('cell phone', track_id=2, minutes_ago=3)
        self.event('cell phone', Event.KIND_DISAPPEAR, track_id=2, is_alert=True)
        self.event('cup', track_id=1)
        self.device.touch()
        self.login(self.owner)
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'woojin0399')        # 로그인한 계정 표시
        self.assertContains(response, '엣지 연결됨')
        self.assertContains(response, '새 경보 1건')
        self.assertContains(response, '휴대폰 #2')
        self.assertContains(response, 'name="mode" value="away"')
        self.assertEqual(len(response.context['recent']), 3)

    def test_viewer_sees_read_only_badge(self):
        self.login(self.viewer)
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'woojin0399 님이 공유 (보기 전용)')
        self.assertContains(response, '엣지 꺼짐')
        self.assertNotContains(response, 'name="mode"')

    def test_no_device(self):
        self.login(self.stranger)
        response = self.client.get(reverse('home'))
        self.assertContains(response, '등록된 책상 카메라가 없습니다')
        self.assertContains(response, '감지 기록이 없습니다')


class DeviceModeTests(WebBase):

    def test_owner_switches_mode(self):
        self.login(self.owner)
        response = self.client.post(reverse('device_mode', args=[self.device.pk]), {'mode': 'away'})
        self.assertRedirects(response, reverse('home'), fetch_redirect_response=False)
        self.device.refresh_from_db()
        self.assertEqual(self.device.mode, Device.MODE_AWAY)
        self.assertIsNotNone(self.device.mode_changed)
        self.assertContains(self.client.get(reverse('home')), '부터 외출 감시 중')

    def test_invalid_mode_ignored(self):
        self.login(self.owner)
        self.client.post(reverse('device_mode', args=[self.device.pk]), {'mode': 'sleep'})
        self.device.refresh_from_db()
        self.assertEqual(self.device.mode, Device.MODE_HOME)

    def test_viewer_cannot_switch(self):
        self.login(self.viewer)
        response = self.client.post(reverse('device_mode', args=[self.device.pk]), {'mode': 'away'})
        self.assertEqual(response.status_code, 404)

    def test_get_not_allowed(self):
        self.login(self.owner)
        self.assertEqual(self.client.get(reverse('device_mode', args=[self.device.pk])).status_code, 405)


class EventListPageTests(WebBase):

    def test_list_filters_and_pages(self):
        for i in range(22):
            self.event('book', track_id=i + 1)
        alert = self.event('cell phone', Event.KIND_DISAPPEAR, is_alert=True)
        self.login(self.viewer)
        response = self.client.get(reverse('event_list'))
        self.assertEqual(response.context['page'].paginator.count, 23)
        self.assertContains(response, '1 / 2')
        self.assertIn(('book', '책'), response.context['labels'])
        response = self.client.get(reverse('event_list'), {'alert': '1', 'page': '1'})
        self.assertEqual(list(response.context['page']), [alert])
        self.assertEqual(response.context['query'], 'alert=1')
        response = self.client.get(reverse('event_list'), {'label': 'book', 'page': '2'})
        self.assertContains(response, '이전')

    def test_invalid_filter_shows_message(self):
        self.event()
        self.login(self.owner)
        response = self.client.get(reverse('event_list'), {'date': 'yesterday'})
        self.assertContains(response, '검색 조건이 올바르지 않습니다')
        self.assertEqual(response.context['page'].paginator.count, 0)


class EventDetailTests(WebBase):

    def test_owner_sees_actions(self):
        event = self.event(kind=Event.KIND_DISAPPEAR, is_alert=True, seen_at=timezone.now(), confidence=0.91)
        self.login(self.owner)
        response = self.client.get(reverse('event_detail', args=[event.pk]))
        self.assertContains(response, '마지막으로 본 시각')
        self.assertContains(response, '감시 모드')
        self.assertContains(response, '확인했어요')
        self.assertContains(response, '0.91')

    def test_viewer_has_no_actions(self):
        event = self.event(is_alert=True)
        self.login(self.viewer)
        response = self.client.get(reverse('event_detail', args=[event.pk]))
        self.assertContains(response, event.title)
        self.assertNotContains(response, '확인했어요')

    def test_stranger_404(self):
        event = self.event()
        self.login(self.stranger)
        self.assertEqual(self.client.get(reverse('event_detail', args=[event.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('event_web_image', args=[event.pk])).status_code, 404)

    def test_images(self):
        event = self.event()
        self.login(self.viewer)
        response = self.client.get(reverse('event_web_image', args=[event.pk]))
        self.assertEqual(response['Content-Type'], 'image/jpeg')
        response = self.client.get(reverse('event_web_thumbnail', args=[event.pk]))
        self.assertLess(len(b''.join(response.streaming_content)), event.image.size)

    def test_owner_checks_alert(self):
        event = self.event(is_alert=True)
        self.login(self.owner)
        response = self.client.post(reverse('event_check', args=[event.pk]), follow=True)
        self.assertContains(response, '확인 처리했습니다')
        event.refresh_from_db()
        self.assertTrue(event.checked)

    def test_viewer_cannot_check_or_delete(self):
        event = self.event(is_alert=True)
        self.login(self.viewer)
        self.assertEqual(self.client.post(reverse('event_check', args=[event.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('event_delete', args=[event.pk])).status_code, 404)

    def test_owner_deletes(self):
        event = self.event()
        self.login(self.owner)
        response = self.client.post(reverse('event_delete', args=[event.pk]))
        self.assertRedirects(response, reverse('event_list'), fetch_redirect_response=False)
        self.assertFalse(Event.objects.exists())
