"""서버 API 호출 테스트 (requests 대신 가짜 응답)"""
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from changedetection import EdgeEvent
from deskguard.client import DeskGuardClient, ServerError


def response(status=200, data=None, text=''):
    res = mock.Mock()
    res.status_code = status
    res.json.return_value = data or {}
    res.text = text
    return res


def make_event(kind='disappear'):
    now = datetime(2026, 12, 6, 21, 3, 15, tzinfo=timezone(timedelta(hours=9)))
    return EdgeEvent(kind, 'cell phone', 2, 'cell phone #2 사라짐 (0399)', now,
                     now - timedelta(seconds=2) if kind == 'disappear' else None, 0.876, b'\xff\xd8jpeg',
                     '210315_cell_phone_2_disappear.jpg', (50, 60, 250, 260) if kind == 'disappear' else None)


class ClientTests(unittest.TestCase):

    def setUp(self):
        self.http = mock.Mock()
        self.client = DeskGuardClient('http://server/', 'woojin0399', 'pw', 'desk-0399', 'run-1', http=self.http)

    def test_login_like_lecture(self):
        self.http.post.return_value = response(data={'token': 'abc123'})
        self.assertEqual(self.client.login(), 'abc123')
        args, kwargs = self.http.post.call_args
        self.assertEqual(args[0], 'http://server/api-token-auth/')
        self.assertEqual(kwargs['data'], {'username': 'woojin0399', 'password': 'pw'})
        self.assertEqual(self.client.headers()['Authorization'], 'JWT abc123')

    def test_login_failure(self):
        self.http.post.return_value = response(400, text='bad credentials')
        with self.assertRaises(ServerError) as ctx:
            self.client.login()
        self.assertEqual(ctx.exception.status, 400)
        self.assertIn('bad credentials', str(ctx.exception))

    def test_heartbeat_logs_in_first_and_returns_config(self):
        config = {'id': 7, 'name': 'desk-0399', 'mode': 'away', 'watch_labels': ['cup'], 'blur_person': True}
        self.http.post.side_effect = [response(data={'token': 'abc'}), response(data=config)]
        self.assertEqual(self.client.heartbeat(fps=7.26), config)
        self.assertEqual(self.client.device_id, 7)
        args, kwargs = self.http.post.call_args
        self.assertEqual(args[0], 'http://server/api_root/devices/heartbeat/')
        self.assertEqual(kwargs['data'], {'name': 'desk-0399', 'session': 'run-1', 'fps': 7.3})

    def test_heartbeat_without_fps(self):
        self.client.token = 'abc'
        self.http.post.return_value = response(data={'id': 1})
        self.client.heartbeat()
        self.assertNotIn('fps', self.http.post.call_args.kwargs['data'])

    def test_post_event_multipart(self):
        self.client.token = 'abc'
        self.client.device_id = 7
        self.http.post.return_value = response(201, data={'id': 57, 'is_alert': True})
        self.assertEqual(self.client.post_event(make_event()), {'id': 57, 'is_alert': True})
        args, kwargs = self.http.post.call_args
        self.assertEqual(args[0], 'http://server/api_root/events/')
        data = kwargs['data']
        self.assertEqual((data['device'], data['kind'], data['label'], data['track_id']), (7, 'disappear', 'cell phone', 2))
        self.assertEqual(data['created'], '2026-12-06T21:03:15+09:00')
        self.assertEqual(data['seen_at'], '2026-12-06T21:03:13+09:00')
        self.assertEqual(data['confidence'], 0.876)
        self.assertEqual(data['box'], '50,60,250,260')          # 서버가 목록용 사진을 이 부분만 잘라 만듦
        self.assertEqual(kwargs['files']['image'][2], 'image/jpeg')

    def test_post_event_registers_device_first(self):
        self.client.token = 'abc'
        self.http.post.side_effect = [response(data={'id': 3}), response(201, data={'id': 1})]
        self.client.post_event(make_event('appear'))
        self.assertEqual(self.http.post.call_args.kwargs['data']['device'], 3)
        self.assertNotIn('seen_at', self.http.post.call_args.kwargs['data'])
        self.assertNotIn('box', self.http.post.call_args.kwargs['data'])

    def test_relogin_once_on_401(self):
        self.client.token = 'old'
        self.http.post.side_effect = [response(401), response(data={'token': 'new'}), response(data={'id': 1})]
        self.client.heartbeat()
        self.assertEqual(self.client.token, 'new')
        self.assertEqual(self.http.post.call_count, 3)

    def test_server_error(self):
        self.client.token = 'abc'
        self.http.post.return_value = response(500, text='oops')
        with self.assertRaises(ServerError):
            self.client.heartbeat()


if __name__ == '__main__':
    unittest.main()
