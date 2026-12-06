"""changedetection.py (detect.py 와 서버 사이) 테스트 - 웹캠·서버 없이 검출 결과를 직접 넣음"""
import io
import os
import pathlib
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import cv2
import numpy as np

import changedetection
from changedetection import ChangeDetection, create_change_detection

NAMES = {i: f'class{i}' for i in range(80)}
NAMES.update({0: 'person', 41: 'cup', 62: 'tv', 67: 'cell phone'})
PERSON, CUP, TV, PHONE = 0, 41, 62, 67
FRAME = 0.15


def det(*items):
    """(cls, x1, y1, x2, y2[, conf]) 목록 -> detect.py 가 넘겨주는 N x 6 배열 (신뢰도 기본 0.85)"""
    rows = [[*item[1:5], item[5] if len(item) > 5 else 0.85, item[0]] for item in items]
    return np.array(rows, dtype=np.float32).reshape(-1, 6)


def frame():
    rng = np.random.default_rng(1)
    return rng.integers(0, 255, (720, 1280, 3), dtype=np.uint8)


class FakeClient:
    host = 'http://server'
    username = 'woojin0399'
    token = 'abcdef123'

    def __init__(self, config):
        self.config = config

    def login(self):
        return self.token

    def heartbeat(self, fps=None):
        return self.config


class FakeUplink:

    def __init__(self):
        self.config = None
        self.events = []
        self.fps = None
        self.started = self.stopped = False

    def set_config(self, config):
        self.config = config

    def get_config(self):
        return self.config

    def start(self):
        self.started = True

    def stop(self):
        self.stopped = True

    def submit(self, event):
        self.events.append(event)


def config(**kw):
    base = {'id': 7, 'name': 'desk-0399', 'mode': 'home', 'watch_labels': ['cup', 'cell phone'],
            'blur_person': True}
    base.update(kw)
    return base


class EdgeTests(unittest.TestCase):

    def setUp(self):
        env = mock.patch.dict(os.environ, {'DESKGUARD_TAG': '0399'})
        env.start()
        self.addCleanup(env.stop)
        self.logs = []
        self.uplink = FakeUplink()
        self.cd = ChangeDetection(NAMES, client=FakeClient(config()), uplink=self.uplink, log=self.logs.append)
        self.cd.realtime = False            # 테스트는 기다리지 않고 영상 시각만 넘김
        self.t = 0.0
        self.image = frame()

    def run_frames(self, n, *items, save_dir=None, image=None):
        for _ in range(n):
            self.cd.add(NAMES, det(*items), save_dir, self.image if image is None else image, self.t)
            self.t += FRAME
        return [(e.kind, e.title) for e in self.uplink.events]

    def test_start_logs_login_and_settings(self):
        self.assertTrue(self.uplink.started)
        self.assertIn('로그인 : woojin0399 @ http://server (토큰 abcdef...)', self.logs[0])
        self.assertIn('판단 기준 - 나타남 0.4초 / 사라짐 2.0초 / 새 물건 신뢰도 0.25 이상, 있던 물건 유지 0.1 이상',
                      self.logs[1])
        self.assertIn('책상 카메라 "desk-0399" (번호 7)', self.logs[2])
        self.assertIn('감시 모드 재실', self.logs[3])
        self.assertIn('감시할 물건 2종', self.logs[3])

    def test_appear_and_disappear_events(self):
        sent = self.run_frames(5, (CUP, 100, 100, 300, 300))
        self.assertEqual(sent, [('appear', 'cup #1 나타남 (0399)')])
        sent = self.run_frames(15)
        self.assertEqual(sent[-1], ('disappear', 'cup #1 사라짐 (0399)'))
        gone = self.uplink.events[-1]
        self.assertAlmostEqual((gone.created - gone.seen_at).total_seconds(), 2.1, delta=0.2)
        picture = cv2.imdecode(np.frombuffer(gone.jpeg, np.uint8), cv2.IMREAD_COLOR)
        self.assertEqual(picture.shape[:2], (540, 960))          # 960 폭으로 줄여서 보냄
        self.assertEqual(gone.box, (75, 75, 225, 225))           # 1280 -> 960 으로 줄인 사진 기준 위치
        self.assertTrue(gone.file_name.endswith('_cup_1_disappear.jpg'))
        self.assertIn('사라짐 cup #1 (마지막', self.logs[-1])

    def test_weak_boxes_only_keep_existing_objects(self):
        # 신뢰도 0.1~0.25 상자 : 있던 컵은 이어 가지만 새 물건은 만들지 않음, 0.1 미만은 무시
        self.run_frames(5, (CUP, 100, 100, 300, 300))
        sent = self.run_frames(20, (CUP, 100, 100, 300, 300, 0.15), (PHONE, 600, 100, 700, 300, 0.2))
        self.assertEqual(sent, [('appear', 'cup #1 나타남 (0399)')])
        sent = self.run_frames(20, (CUP, 100, 100, 300, 300, 0.05))
        self.assertEqual(sent[-1], ('disappear', 'cup #1 사라짐 (0399)'))

    def test_photo_footer_is_ascii(self):
        # OpenCV 기본 글꼴은 한글을 못 그려서(??? 로 나옴) 사진 아래 글씨는 영어로
        with mock.patch.object(changedetection.drawing, 'event_picture',
                               wraps=changedetection.drawing.event_picture) as picture:
            self.run_frames(5, (CUP, 100, 100, 300, 300))
        footer = picture.call_args.args[4]
        self.assertTrue(footer.isascii())
        self.assertTrue(footer.startswith('cup #1 appear (0399)  '))

    def test_unwatched_label_ignored_until_setting_changes(self):
        # F2 : 앱에서 감시할 물건에 TV 를 추가하면 다음 프레임부터 추적
        self.run_frames(5, (TV, 100, 100, 300, 300))
        self.assertEqual(self.uplink.events, [])
        self.uplink.config = config(watch_labels=['tv'])
        self.run_frames(5, (TV, 100, 100, 300, 300))
        self.assertEqual(self.uplink.events[0].label, 'tv')
        self.assertIn('감시할 물건 1종 : tv', self.logs[-2])

    def test_removed_label_stops_tracking_without_alert(self):
        self.run_frames(5, (CUP, 100, 100, 300, 300))
        self.uplink.config = config(watch_labels=['cell phone'])
        self.run_frames(20)
        self.assertEqual([e.kind for e in self.uplink.events], ['appear'])

    def test_mode_change_logged(self):
        self.uplink.config = config(mode='away', blur_person=False)
        self.run_frames(1)
        self.assertIn('감시 모드 외출', self.logs[-1])
        self.assertIn('사람 흐림 끔', self.logs[-1])
        self.assertEqual(self.cd.mode, 'away')

    def test_same_config_object_not_reapplied(self):
        before = len(self.logs)
        self.uplink.config = dict(self.uplink.config)       # 내용이 같은 새 설정
        self.run_frames(1)
        self.assertEqual(len(self.logs), before)

    def test_person_only_sent_in_away_mode(self):
        self.run_frames(5, (PERSON, 0, 0, 400, 700))
        self.assertEqual(self.uplink.events, [])            # 재실 : 본인이라 안 보냄
        self.uplink.config = config(mode='away')
        self.run_frames(20)                                 # 사람 사라짐은 보내지 않음
        self.run_frames(5, (PERSON, 0, 0, 400, 700))
        self.assertEqual([(e.kind, e.label) for e in self.uplink.events], [('appear', 'person')])

    def test_people_blurred_in_home_mode(self):
        # F3 : 재실 모드에서 물건이 나타날 때 같이 찍힌 사람은 흐리게
        self.run_frames(5, (CUP, 800, 100, 1000, 300), (PERSON, 0, 0, 400, 700))
        picture = cv2.imdecode(np.frombuffer(self.uplink.events[0].jpeg, np.uint8), cv2.IMREAD_COLOR)
        small = cv2.resize(self.image, (960, 540), interpolation=cv2.INTER_AREA)
        person = picture[60:500, 20:280].astype(float)
        self.assertLess(person.std(), small[60:500, 20:280].astype(float).std() / 2)

    def test_people_not_blurred_in_away_mode(self):
        self.uplink.config = config(mode='away')
        self.run_frames(5, (CUP, 800, 100, 1000, 300), (PERSON, 0, 0, 400, 700))
        cup = next(e for e in self.uplink.events if e.label == 'cup')
        picture = cv2.imdecode(np.frombuffer(cup.jpeg, np.uint8), cv2.IMREAD_COLOR)
        self.assertGreater(picture[60:500, 20:280].astype(float).std(), 25)   # 흐리면 5 이하

    def test_blur_can_be_turned_off(self):
        self.uplink.config = config(blur_person=False)
        self.run_frames(5, (CUP, 800, 100, 1000, 300), (PERSON, 0, 0, 400, 700))
        picture = cv2.imdecode(np.frombuffer(self.uplink.events[0].jpeg, np.uint8), cv2.IMREAD_COLOR)
        self.assertGreater(picture[60:500, 20:280].astype(float).std(), 25)   # 흐리면 5 이하

    def test_saves_copy_like_lecture_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.run_frames(5, (CUP, 100, 100, 300, 300), save_dir=pathlib.Path(tmp))
            saved = list(pathlib.Path(tmp).glob('detected/*/*/*/*.jpg'))
            self.assertEqual(len(saved), 1)

    def test_annotate_and_close(self):
        self.run_frames(5, (CUP, 100, 100, 300, 300))
        image = np.zeros((720, 1280, 3), np.uint8)
        self.cd.annotate(image, self.t)
        self.assertTrue(image[:40].any())
        self.cd.annotate(np.zeros((720, 1280, 3), np.uint8))     # 웹캠 (now 없이)
        self.cd.close()
        self.assertTrue(self.uplink.stopped)

    def test_video_file_paced_to_real_time(self):
        self.cd.realtime = True
        self.cd.sleep = mock.Mock()
        self.cd.add(NAMES, det(), None, self.image, 10.0)         # 첫 프레임 : 기준만 잡음
        self.cd.sleep.assert_not_called()
        self.cd.add(NAMES, det(), None, self.image, 11.5)         # 영상 1.5초 뒤 -> 약 1.5초 기다림
        self.assertAlmostEqual(self.cd.sleep.call_args.args[0], 1.5, delta=0.2)

    def test_realtime_setting(self):
        with mock.patch.dict(os.environ, {'DESKGUARD_REALTIME': '0'}):
            cd = ChangeDetection(NAMES, client=FakeClient(config()), uplink=FakeUplink(), log=self.logs.append)
        self.assertFalse(cd.realtime)
        self.assertTrue(self.cd.__class__(NAMES, client=FakeClient(config()), uplink=FakeUplink(),
                                          log=self.logs.append).realtime)       # 기본은 켜짐

    def test_wall_clock_when_no_time_given(self):
        self.cd.add(NAMES, det((CUP, 100, 100, 300, 300)), None, self.image)
        self.assertEqual(len(self.cd.tracker.tracks), 1)

    def test_fps_reported_every_5_seconds(self):
        with mock.patch('changedetection.time.monotonic', side_effect=[106.0, 106.0]):
            self.cd.fps_started = 100.0
            self.cd.frames = 41
            self.cd._count_fps()
        self.assertAlmostEqual(self.uplink.fps, 7.0)
        self.assertEqual(self.cd.frames, 0)


class FactoryTests(unittest.TestCase):

    def test_default_is_deskguard(self):
        with mock.patch.object(changedetection, 'ChangeDetection') as cls:
            create_change_detection(NAMES)
        cls.assert_called_once_with(NAMES)

    def test_compare_mode_uses_lecture_code(self):
        with mock.patch.dict(os.environ, {'DESKGUARD_COMPARE': 'ch08'}), \
                mock.patch('ch08_changedetection.Ch08ChangeDetection') as cls:
            create_change_detection(NAMES)
        cls.assert_called_once_with(NAMES)


class Ch08Tests(unittest.TestCase):
    # 적용 전 측정용 강의 코드 방식이 강의 코드처럼 동작하는지

    def setUp(self):
        from ch08_changedetection import Ch08ChangeDetection
        token = mock.Mock()
        token.json.return_value = {'token': 'tok123456'}
        patcher = mock.patch('ch08_changedetection.requests.post', return_value=token)
        self.post = patcher.start()
        self.addCleanup(patcher.stop)
        with redirect_stdout(io.StringIO()):
            self.cd = Ch08ChangeDetection(NAMES)
        self.cd.tag = '0399'
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.post.reset_mock()

    def run_frames(self, *frames):
        out = io.StringIO()
        with redirect_stdout(out):
            for items in frames:
                self.cd.add(NAMES, det(*items), pathlib.Path(self.tmp.name), frame())
        return [call.kwargs['data']['title'] for call in self.post.call_args_list], out.getvalue()

    def test_flicker_posts_same_cup_twice(self):
        cup = (CUP, 100, 100, 300, 300)
        titles, out = self.run_frames([cup], [], [cup])
        self.assertEqual(titles, ['cup (0399)', 'cup (0399)'])
        self.assertIn('게시 2번째', out)

    def test_lecture_confidence_025(self):
        # detect.py 기본값을 0.1 로 낮춰도 강의 방식은 0.25 미만을 무시 (적용 전 측정이 강의 코드와 같게)
        titles, _ = self.run_frames([(CUP, 100, 100, 300, 300, 0.2)], [(CUP, 100, 100, 300, 300, 0.3)])
        self.assertEqual(titles, ['cup (0399)'])

    def test_two_cups_are_one_class(self):
        titles, _ = self.run_frames([(CUP, 100, 100, 300, 300), (CUP, 500, 100, 700, 300)],
                                    [(CUP, 100, 100, 300, 300)])
        self.assertEqual(titles, ['cup (0399)'])     # 하나 치워도 변화 없음

    def test_interface(self):
        image = frame()
        self.assertIs(self.cd.annotate(image), image)
        self.cd.close()


if __name__ == '__main__':
    unittest.main()
