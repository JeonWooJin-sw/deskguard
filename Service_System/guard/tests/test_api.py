import os

from django.test import override_settings
from PIL import Image
from django.utils import timezone
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from guard.models import Device, Event

from .helpers import DataMixin, PASSWORD, TempMediaMixin, jpeg

DEVICES = '/api_root/devices/'
EVENTS = '/api_root/events/'


class ApiBase(DataMixin, TempMediaMixin, APITestCase):

    def login(self, user, keyword='Token'):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'{keyword} {token.key}')

    def post_event(self, **data):
        body = {'device': self.device.pk, 'kind': 'appear', 'label': 'cell phone', 'track_id': 1,
                'session': 'run-1', 'image': jpeg()}
        body.update(data)
        return self.client.post(EVENTS, body, format='multipart')


class AuthTests(ApiBase):

    def test_anonymous_gets_401_everywhere(self):
        event = self.event()
        for url in (DEVICES, f'{DEVICES}{self.device.pk}/', f'{DEVICES}{self.device.pk}/status/', EVENTS,
                    f'{EVENTS}{event.pk}/', f'{EVENTS}{event.pk}/image/', f'{EVENTS}{event.pk}/thumbnail/'):
            self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED, url)

    def test_token_from_api_token_auth(self):
        response = self.client.post('/api-token-auth/', {'username': 'woojin0399', 'password': PASSWORD})
        self.client.credentials(HTTP_AUTHORIZATION='Token ' + response.data['token'])
        self.assertEqual(self.client.get(DEVICES).status_code, status.HTTP_200_OK)

    def test_jwt_keyword_like_lecture_code(self):
        self.login(self.owner, keyword='JWT')
        self.assertEqual(self.client.get(DEVICES).status_code, status.HTTP_200_OK)


class DeviceApiTests(ApiBase):

    def test_list_shows_own_and_shared_devices(self):
        Device.objects.create(owner=self.stranger, name='other desk')
        self.login(self.owner)
        data = self.client.get(DEVICES).data
        self.assertEqual([d['name'] for d in data], ['desk-0399'])
        self.assertTrue(data[0]['is_owner'])
        self.assertEqual(data[0]['owner'], 'woojin0399')

        self.login(self.viewer)
        data = self.client.get(DEVICES).data
        self.assertEqual([d['name'] for d in data], ['desk-0399'])
        self.assertFalse(data[0]['is_owner'])

        self.login(self.stranger)
        self.assertEqual([d['name'] for d in self.client.get(DEVICES).data], ['other desk'])

    def test_stranger_cannot_see_device(self):
        self.login(self.stranger)
        response = self.client.get(f'{DEVICES}{self.device.pk}/')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_owner_changes_mode_and_watch_labels(self):
        # F2 : 앱에서 바꾼 설정이 서버에 저장되고 엣지가 heartbeat 응답으로 받아 감
        self.login(self.owner)
        response = self.client.patch(f'{DEVICES}{self.device.pk}/', {
            'mode': 'away', 'watch_labels': ['cup', 'cell phone', 'cup'], 'blur_person': False}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.device.refresh_from_db()
        self.assertEqual(self.device.mode, 'away')
        self.assertIsNotNone(self.device.mode_changed)                     # 외출 시작 시각
        self.assertIsNotNone(response.data['mode_changed'])
        self.assertEqual(self.device.watch_labels, ['cup', 'cell phone'])   # 중복 제거
        self.assertFalse(self.device.blur_person)

    def test_mode_changed_only_when_mode_really_changes(self):
        self.login(self.owner)
        url = f'{DEVICES}{self.device.pk}/'
        self.client.patch(url, {'watch_labels': ['cup']}, format='json')
        self.client.patch(url, {'mode': 'home'}, format='json')            # 이미 재실 모드
        self.device.refresh_from_db()
        self.assertIsNone(self.device.mode_changed)
        self.client.patch(url, {'mode': 'away'}, format='json')
        self.device.refresh_from_db()
        first = self.device.mode_changed
        self.client.patch(url, {'mode': 'away', 'blur_person': False}, format='json')
        self.device.refresh_from_db()
        self.assertEqual(self.device.mode_changed, first)

    def test_name_and_session_are_read_only(self):
        self.login(self.owner)
        self.client.patch(f'{DEVICES}{self.device.pk}/', {'name': 'x', 'session': 'y'}, format='json')
        self.device.refresh_from_db()
        self.assertEqual((self.device.name, self.device.session), ('desk-0399', 'run-1'))

    def test_invalid_settings_rejected(self):
        self.login(self.owner)
        url = f'{DEVICES}{self.device.pk}/'
        self.assertIn('watch_labels', self.client.patch(url, {'watch_labels': ['wallet']}, format='json').data)
        self.assertIn('watch_labels', self.client.patch(url, {'watch_labels': 'cup'}, format='json').data)
        self.assertIn('watch_labels', self.client.patch(url, {'watch_labels': [1]}, format='json').data)
        self.assertIn('mode', self.client.patch(url, {'mode': 'sleep'}, format='json').data)

    def test_viewer_cannot_change_settings(self):
        self.login(self.viewer)
        response = self.client.patch(f'{DEVICES}{self.device.pk}/', {'mode': 'away'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_put_and_create_not_allowed(self):
        self.login(self.owner)
        self.assertEqual(self.client.put(f'{DEVICES}{self.device.pk}/', {}).status_code,
                         status.HTTP_405_METHOD_NOT_ALLOWED)
        self.assertEqual(self.client.post(DEVICES, {'name': 'x'}).status_code, status.HTTP_405_METHOD_NOT_ALLOWED)

    def test_heartbeat_registers_new_device(self):
        self.login(self.stranger)
        response = self.client.post(f'{DEVICES}heartbeat/', {'name': 'lab desk', 'session': 's-1', 'fps': 7.5})
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        device = Device.objects.get(owner=self.stranger, name='lab desk')
        self.assertEqual(device.session, 's-1')
        self.assertTrue(response.data['online'])
        self.assertEqual(response.data['watch_labels'], device.watch_labels)

    def test_heartbeat_returns_current_settings(self):
        self.device.mode = 'away'
        self.device.watch_labels = ['laptop']
        self.device.save()
        self.login(self.owner)
        response = self.client.post(f'{DEVICES}heartbeat/', {'name': 'desk-0399', 'session': 'run-2'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual((response.data['id'], response.data['mode'], response.data['watch_labels']),
                         (self.device.pk, 'away', ['laptop']))
        self.device.refresh_from_db()
        self.assertEqual(self.device.session, 'run-2')

    def test_heartbeat_requires_name_and_session(self):
        self.login(self.owner)
        response = self.client.post(f'{DEVICES}heartbeat/', {})
        self.assertEqual(set(response.data), {'name', 'session'})

    def test_status(self):
        self.event('cell phone', track_id=2, minutes_ago=3)
        alert = self.event('cell phone', Event.KIND_DISAPPEAR, track_id=2, minutes_ago=1, is_alert=True,
                           seen_at=timezone.now())
        self.event('cup', track_id=1)
        self.login(self.viewer)
        data = self.client.get(f'{DEVICES}{self.device.pk}/status/').data
        self.assertEqual((data['present_count'], data['gone_count'], data['alert_count']), (1, 1, 1))
        self.assertEqual(data['latest_alert']['id'], alert.pk)
        phone, cup = data['objects']
        self.assertEqual((phone['label_ko'], phone['track_id'], phone['state']), ('휴대폰', 2, 'gone'))
        self.assertEqual(phone['event_id'], alert.pk)
        self.assertIsNotNone(phone['seen_at'])
        self.assertEqual(cup['state'], 'present')
        self.assertTrue(cup['thumbnail_url'].startswith('http://testserver/api_root/events/'))

    def test_status_without_alert(self):
        self.login(self.owner)
        data = self.client.get(f'{DEVICES}{self.device.pk}/status/').data
        self.assertIsNone(data['latest_alert'])
        self.assertEqual(data['objects'], [])


class EventCreateTests(ApiBase):

    def test_owner_posts_event(self):
        self.login(self.owner)
        response = self.post_event(title='cell phone #1 나타남 (0399)', confidence=0.87)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        event = Event.objects.get(pk=response.data['id'])
        self.assertEqual(event.title, 'cell phone #1 나타남 (0399)')
        self.assertFalse(event.is_alert)                # 재실 모드는 기록만
        self.assertEqual((event.mode, response.data['mode_display']), ('home', '재실'))
        self.assertTrue(event.thumbnail)
        self.assertEqual(response.data['label_ko'], '휴대폰')
        self.assertTrue(response.data['image_url'].endswith(f'/api_root/events/{event.pk}/image/'))
        self.device.refresh_from_db()
        self.assertIsNotNone(self.device.last_seen)

    def test_disappear_in_away_mode_is_alert(self):
        # F1 : 외출 모드에서 사라지면 경보
        self.device.mode = 'away'
        self.device.save()
        self.login(self.owner)
        data = self.post_event(kind='disappear', seen_at='2026-12-06T14:31:58+09:00').data
        self.assertTrue(data['is_alert'])
        self.assertEqual(data['kind_display'], '사라짐')
        self.assertEqual((data['mode'], data['mode_display']), ('away', '외출'))   # 그때의 모드를 같이 저장
        self.assertFalse(self.post_event(kind='appear', label='cup').data['is_alert'])
        self.assertTrue(self.post_event(kind='appear', label='person').data['is_alert'])

    def test_box_makes_object_thumbnail_and_position(self):
        self.login(self.owner)
        data = self.post_event(kind='disappear', box='10,400,200,530').data
        self.assertEqual(data['box'], [10, 400, 200, 530])
        self.assertEqual(data['position'], '왼쪽 아래')
        event = Event.objects.get(pk=data['id'])
        with Image.open(event.thumbnail.path) as thumb:
            self.assertEqual(thumb.width * 3, thumb.height * 4)

    def test_invalid_box_rejected(self):
        self.login(self.owner)
        for box in ('1,2,3', 'a,b,c,d', '10,10,5,20', '-1,0,5,5'):
            response = self.post_event(box=box)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST, box)
            self.assertIn('box', response.data)

    def test_disappear_in_home_mode_is_not_alert(self):
        self.login(self.owner)
        self.assertFalse(self.post_event(kind='disappear').data['is_alert'])

    def test_cannot_post_to_others_device(self):
        other = Device.objects.create(owner=self.stranger, name='other')
        self.login(self.owner)
        response = self.post_event(device=other.pk)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('device', response.data)

    def test_viewer_cannot_post(self):
        self.login(self.viewer)
        self.assertEqual(self.post_event().status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Event.objects.exists())

    def test_validation(self):
        self.login(self.owner)
        self.assertIn('label', self.post_event(label='wallet').data)
        self.assertIn('track_id', self.post_event(track_id=0).data)
        self.assertIn('kind', self.post_event(kind='moved').data)
        response = self.client.post(EVENTS, {'device': self.device.pk, 'kind': 'appear', 'label': 'cup',
                                             'track_id': 1}, format='multipart')
        self.assertIn('image', response.data)

    @override_settings(MAX_UPLOAD_IMAGE_SIZE=100)
    def test_too_large_image(self):
        self.login(self.owner)
        self.assertIn('MB 이하', str(self.post_event().data['image']))


class EventListTests(ApiBase):

    def setUp(self):
        super().setUp()
        self.phone_in = self.event('cell phone', track_id=2, minutes_ago=30)
        self.phone_out = self.event('cell phone', Event.KIND_DISAPPEAR, track_id=2, minutes_ago=20, is_alert=True)
        self.cup = self.event('cup', track_id=1, minutes_ago=10)
        other = Device.objects.create(owner=self.stranger, name='other')
        self.hidden = self.event('book', device=other)

    def ids(self, **params):
        response = self.client.get(EVENTS, params)
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        return [e['id'] for e in response.data['results']]

    def test_newest_first_and_only_visible(self):
        self.login(self.viewer)
        self.assertEqual(self.ids(), [self.cup.pk, self.phone_out.pk, self.phone_in.pk])

    def test_filters(self):
        self.login(self.owner)
        today = timezone.localdate().isoformat()
        self.assertEqual(self.ids(label='cell phone'), [self.phone_out.pk, self.phone_in.pk])
        self.assertEqual(self.ids(kind='disappear'), [self.phone_out.pk])
        self.assertEqual(self.ids(alert='1'), [self.phone_out.pk])
        self.assertEqual(self.ids(alert='0', checked='false'), [self.cup.pk, self.phone_in.pk])
        self.assertEqual(self.ids(track='1'), [self.cup.pk])
        self.assertEqual(self.ids(after=self.phone_out.pk), [self.cup.pk])
        self.assertEqual(self.ids(device=self.device.pk, date=today), [self.cup.pk, self.phone_out.pk, self.phone_in.pk])
        self.assertEqual(self.ids(date='2020-01-01'), [])

    def test_invalid_filters(self):
        self.login(self.owner)
        for params, field in (({'date': '2026-13-40'}, 'date'), ({'label': 'wallet'}, 'label'),
                              ({'kind': 'moved'}, 'kind'), ({'alert': 'maybe'}, 'alert'),
                              ({'track': 'x'}, 'track'), ({'after': '-1'}, 'after')):
            response = self.client.get(EVENTS, params)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn(field, response.data)

    def test_pagination(self):
        for i in range(25):
            self.event('book', track_id=i + 1)
        self.login(self.owner)
        data = self.client.get(EVENTS).data
        self.assertEqual((data['count'], len(data['results'])), (28, 20))
        self.assertIsNotNone(data['next'])
        self.assertEqual(len(self.client.get(EVENTS, {'size': 5}).data['results']), 5)

    def test_retrieve(self):
        self.login(self.viewer)
        data = self.client.get(f'{EVENTS}{self.phone_out.pk}/').data
        self.assertEqual((data['label'], data['track_id'], data['kind']), ('cell phone', 2, 'disappear'))
        self.login(self.owner)
        self.assertEqual(self.client.get(f'{EVENTS}{self.hidden.pk}/').status_code, status.HTTP_404_NOT_FOUND)


class EventUpdateDeleteTests(ApiBase):

    def test_owner_checks_alert(self):
        event = self.event(kind=Event.KIND_DISAPPEAR, is_alert=True)
        self.login(self.owner)
        data = self.client.patch(f'{EVENTS}{event.pk}/', {'checked': True}, format='json').data
        self.assertTrue(data['checked'])
        self.assertIsNotNone(data['checked_at'])
        data = self.client.patch(f'{EVENTS}{event.pk}/', {'checked': False}, format='json').data
        self.assertEqual((data['checked'], data['checked_at']), (False, None))

    def test_patch_ignores_other_fields(self):
        event = self.event()
        self.login(self.owner)
        self.client.patch(f'{EVENTS}{event.pk}/', {'label': 'cup'}, format='json')
        event.refresh_from_db()
        self.assertEqual(event.label, 'cell phone')

    def test_viewer_cannot_check_or_delete(self):
        event = self.event(is_alert=True)
        self.login(self.viewer)
        self.assertEqual(self.client.patch(f'{EVENTS}{event.pk}/', {'checked': True}, format='json').status_code,
                         status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.delete(f'{EVENTS}{event.pk}/').status_code, status.HTTP_403_FORBIDDEN)

    def test_owner_deletes_event_and_files(self):
        event = self.event()
        path = event.image.path
        self.login(self.owner)
        self.assertEqual(self.client.delete(f'{EVENTS}{event.pk}/').status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(os.path.exists(path))


class EventImageTests(ApiBase):
    # F3 : 사진은 권한을 확인하는 주소로만 받을 수 있음

    def test_owner_and_viewer_get_image(self):
        event = self.event()
        for user in (self.owner, self.viewer):
            self.login(user)
            response = self.client.get(f'{EVENTS}{event.pk}/image/')
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(response['Content-Type'], 'image/jpeg')
            self.assertIn('private', response['Cache-Control'])
            self.assertTrue(b''.join(response.streaming_content).startswith(b'\xff\xd8'))

    def test_thumbnail(self):
        event = self.event()
        self.login(self.owner)
        response = self.client.get(f'{EVENTS}{event.pk}/thumbnail/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertLess(len(b''.join(response.streaming_content)), event.image.size)

    def test_thumbnail_falls_back_to_image(self):
        event = self.event(thumbnail=False)
        self.login(self.owner)
        response = self.client.get(f'{EVENTS}{event.pk}/thumbnail/')
        self.assertEqual(len(b''.join(response.streaming_content)), event.image.size)

    def test_stranger_gets_404(self):
        event = self.event()
        self.login(self.stranger)
        self.assertEqual(self.client.get(f'{EVENTS}{event.pk}/image/').status_code, status.HTTP_404_NOT_FOUND)

    def test_missing_file_gives_404(self):
        event = self.event()
        os.remove(event.image.path)
        self.login(self.owner)
        self.assertEqual(self.client.get(f'{EVENTS}{event.pk}/image/').status_code, status.HTTP_404_NOT_FOUND)

    def test_not_served_from_public_media(self):
        event = self.event()
        self.client.login(username='woojin0399', password=PASSWORD)
        self.assertEqual(self.client.get('/media/' + event.image.name).status_code, status.HTTP_404_NOT_FOUND)


class HttpsBehindProxyTests(ApiBase):

    def test_urls_are_https_behind_pythonanywhere_proxy(self):
        # PythonAnywhere 처럼 앞단 프록시가 https 를 처리하면 사진 주소도 https 로 (토큰 보호)
        event = self.event()
        self.login(self.owner)
        response = self.client.get(f'{EVENTS}{event.pk}/', HTTP_HOST='woojin123123.pythonanywhere.com',
                                   HTTP_X_FORWARDED_PROTO='https')
        self.assertTrue(response.data['image_url'].startswith('https://woojin123123.pythonanywhere.com/'))
