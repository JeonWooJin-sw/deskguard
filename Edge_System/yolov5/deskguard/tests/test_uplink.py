"""통신 스레드 테스트 (가짜 서버, 가짜 시계)"""
import time
import unittest
from types import SimpleNamespace

from deskguard.client import ServerError
from deskguard.uplink import Uplink


class FakeClient:

    def __init__(self):
        self.config = {'id': 1, 'mode': 'home'}
        self.posted = []
        self.fail = []          # 다음 전송들에서 낼 오류
        self.beats = 0
        self.beat_error = None

    def heartbeat(self, fps=None):
        self.beats += 1
        if self.beat_error:
            raise self.beat_error
        return dict(self.config, fps=fps)

    def post_event(self, event):
        if self.fail:
            raise self.fail.pop(0)
        self.posted.append(event.title)
        return {'id': len(self.posted), 'is_alert': event.title.endswith('사라짐')}


def ev(title):
    return SimpleNamespace(title=title)


class UplinkTests(unittest.TestCase):

    def setUp(self):
        self.t = 0.0
        self.logs = []
        self.client = FakeClient()
        self.up = Uplink(self.client, heartbeat_interval=5, retry_interval=5, max_pending=3,
                         log=self.logs.append, clock=lambda: self.t)

    def test_sends_in_order_and_logs_alert(self):
        self.up.submit(ev('cup #1 나타남'))
        self.up.submit(ev('cell phone #2 사라짐'))
        self.up.step()
        self.assertEqual(self.client.posted, ['cup #1 나타남', 'cell phone #2 사라짐'])
        self.assertEqual(self.up.sent, 2)
        self.assertIn('★경보', self.logs[-1])

    def test_heartbeat_every_5_seconds_updates_config(self):
        # F2 : 서버(앱)에서 바꾼 모드가 다음 heartbeat 응답으로 들어옴
        self.up.fps = 7.5
        self.up.step()
        self.assertEqual(self.up.get_config()['fps'], 7.5)
        self.client.config = {'id': 1, 'mode': 'away'}
        self.t = 4.9
        self.up.step()
        self.assertEqual(self.up.get_config()['mode'], 'home')
        self.t = 5.0
        self.up.step()
        self.assertEqual(self.up.get_config()['mode'], 'away')
        self.assertEqual(self.client.beats, 2)

    def test_heartbeat_failure_keeps_running(self):
        self.client.beat_error = ConnectionError('offline')
        self.up.step()
        self.assertIsNone(self.up.get_config())
        self.assertIn('heartbeat 실패', self.logs[0])

    def test_network_error_retried_later(self):
        self.client.fail = [ConnectionError('wifi off')]
        self.up.submit(ev('cup #1 나타남'))
        self.up.step()
        self.assertEqual(self.client.posted, [])
        self.assertIn('5초 뒤 다시 보냄', self.logs[-1])
        self.t = 2
        self.up.step()                  # 아직 기다리는 중
        self.assertEqual(self.client.posted, [])
        self.t = 5
        self.up.step()
        self.assertEqual(self.client.posted, ['cup #1 나타남'])

    def test_server_5xx_retried_but_4xx_dropped(self):
        self.client.fail = [ServerError(503, 'busy')]
        self.up.submit(ev('a'))
        self.up.step()
        self.assertEqual(len(self.up.pending), 1)
        self.client.fail = [ServerError(400, '{"label": ["bad"]}')]
        self.t = 5
        self.up.submit(ev('b'))
        self.up.step()
        self.assertEqual(self.client.posted, ['b'])
        self.assertEqual(self.up.dropped, 1)
        self.assertTrue(any('거절해서 버림' in line for line in self.logs))

    def test_pending_limit_drops_oldest(self):
        self.client.fail = [ConnectionError('x')]
        for name in 'abcde':
            self.up.submit(ev(name))
        self.up.step()
        self.assertEqual([e.title for e in self.up.pending], ['c', 'd', 'e'])
        self.assertEqual(self.up.dropped, 2)

    def test_thread_start_and_stop(self):
        up = Uplink(self.client, log=self.logs.append)
        up.start()
        up.submit(ev('cup #1 나타남'))
        deadline = time.time() + 3
        while not self.client.posted and time.time() < deadline:
            time.sleep(0.05)
        up.stop()
        self.assertEqual(self.client.posted, ['cup #1 나타남'])
        self.assertFalse(up._thread.is_alive())

    def test_stop_reports_unsent(self):
        self.client.fail = [ConnectionError('x')] * 10
        up = Uplink(self.client, log=self.logs.append, retry_interval=60)
        up.submit(ev('a'))
        up.start()
        time.sleep(0.3)
        up.stop()
        self.assertIn('보내지 못한 이벤트 1건', self.logs[-1])

    def test_stop_without_start(self):
        Uplink(self.client, log=self.logs.append).stop()
        self.assertEqual(self.logs, [])


if __name__ == '__main__':
    unittest.main()
