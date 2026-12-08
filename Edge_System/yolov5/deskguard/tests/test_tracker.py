"""물건 추적 테스트 (웹캠 없이 검출 결과를 직접 넣어서 확인)

실행 : python -m unittest discover -s deskguard/tests -t . -v
"""
import unittest

from deskguard.tracker import APPEAR, DISAPPEAR, Detection, ObjectTracker, iou

CUP_A = (100, 100, 200, 220)
CUP_B = (400, 100, 500, 220)
PHONE = (250, 300, 330, 450)
FRAME = 0.15        # 웹캠 약 7fps


def cup(box=CUP_A, conf=0.8):
    return Detection('cup', box, conf)


def phone(box=PHONE, conf=0.8):
    return Detection('cell phone', box, conf)


class Runner:
    """프레임 시각을 0.15초씩 늘려 가며 tracker.update 호출"""

    def __init__(self, tracker=None):
        self.tracker = tracker or ObjectTracker()
        self.t = 0.0
        self.log = []

    def run(self, frames, *detections):
        for _ in range(frames):
            for change in self.tracker.update(list(detections), self.t, image='frame@%.2f' % self.t):
                self.log.append((change.kind, change.track.name))
            self.t += FRAME
        return self.log


class IouTests(unittest.TestCase):

    def test_iou(self):
        self.assertEqual(iou(CUP_A, CUP_A), 1.0)
        self.assertEqual(iou(CUP_A, CUP_B), 0.0)
        self.assertAlmostEqual(iou((0, 0, 10, 10), (5, 0, 15, 10)), 50 / 150)
        self.assertEqual(iou((0, 0, 0, 0), (0, 0, 0, 0)), 0.0)


class AppearTests(unittest.TestCase):

    def test_appears_after_04_seconds_and_3_frames(self):
        r = Runner()
        r.run(3, cup())                     # 0.0, 0.15, 0.30 초 : 아직 후보
        self.assertEqual(r.log, [])
        r.run(1, cup())                     # 0.45 초 : 나타남
        self.assertEqual(r.log, [(APPEAR, 'cup #1')])
        r.run(20, cup())                    # 계속 있어도 다시 게시하지 않음
        self.assertEqual(len(r.log), 1)

    def test_short_false_detection_ignored(self):
        # 강의 코드는 1프레임만 잡혀도 게시했음 (책상에 없는 toilet, umbrella 등)
        r = Runner()
        r.run(2, phone())
        r.run(1)
        r.run(2, phone())
        r.run(5)
        self.assertEqual(r.log, [])
        self.assertEqual(r.tracker.tracks, [])

    def test_immediate_mode(self):
        tracker = ObjectTracker(appear_seconds=0, min_appear_frames=1)
        changes = tracker.update([cup()], 0.0)
        self.assertEqual([(c.kind, c.track.name) for c in changes], [(APPEAR, 'cup #1')])


class SameObjectTests(unittest.TestCase):
    # 요구조건 1-3 : 한 종류의 객체를 동일한 객체로

    def test_flicker_keeps_same_number(self):
        # 2초 안에 다시 잡히면 같은 물건 (강의 코드는 0 -> 1 이 다시 생겨서 또 게시)
        r = Runner()
        r.run(5, cup())
        r.run(4)                            # 0.6초 놓침
        r.run(5, cup((104, 98, 204, 218)))  # 조금 흔들린 상자
        self.assertEqual(r.log, [(APPEAR, 'cup #1')])

    def test_two_cups_get_two_numbers(self):
        r = Runner()
        r.run(5, cup(CUP_A), cup(CUP_B))
        self.assertEqual(sorted(r.log), [(APPEAR, 'cup #1'), (APPEAR, 'cup #2')])

    def test_one_of_two_cups_disappears(self):
        # 강의 코드는 컵이 하나라도 남아 있으면 cup=1 이라 변화가 없음
        r = Runner()
        r.run(5, cup(CUP_A), cup(CUP_B))
        numbers = {t.box: t.number for t in r.tracker.tracks}
        r.log.clear()
        r.run(20, cup(CUP_A))
        self.assertEqual(r.log, [(DISAPPEAR, f'cup #{numbers[CUP_B]}')])
        self.assertEqual([t.name for t in r.tracker.present_tracks()], [f'cup #{numbers[CUP_A]}'])

    def test_moved_while_hidden_reattached(self):
        # 손에 가려졌다가 살짝 옮겨진 자리에서 다시 보이면 (IoU 0.3 미만이어도) 같은 물건
        r = Runner()
        r.run(5, phone())
        r.run(3)
        moved = (285, 330, 365, 480)        # 원래 상자와 IoU 약 0.27, 중심은 원래 상자 안
        self.assertLess(iou(PHONE, moved), 0.3)
        r.run(10, phone(moved))
        self.assertEqual(r.log, [(APPEAR, 'cell phone #1')])

    def test_far_away_object_is_new(self):
        r = Runner()
        r.run(5, phone())
        r.run(5, phone((600, 50, 680, 200)))
        r.run(20, phone((600, 50, 680, 200)))
        self.assertEqual(r.log, [(APPEAR, 'cell phone #1'), (APPEAR, 'cell phone #2'),
                                 (DISAPPEAR, 'cell phone #1')])

    def test_one_detection_per_object(self):
        # 한 물건 위에 상자가 두 개 겹쳐 나오면 IoU 가 큰 쪽만 이어 붙이고, 나머지는 같은 물건의 상자라 후보도 만들지 않음
        r = Runner()
        r.run(5, cup(CUP_A))
        r.run(1, cup((102, 101, 202, 221)), cup((110, 110, 210, 230)))
        names = sorted((t.name, t.present) for t in r.tracker.tracks)
        self.assertEqual(names, [('cup #1', True)])
        self.assertEqual(r.tracker.tracks[0].box, (102, 101, 202, 221))

    def test_label_flip_at_same_spot_is_same_object(self):
        # YOLO 가 같은 컵을 cup / mouse 로 번갈아 판단해도 컵 #1 하나로 봄 (예전에는 컵 '사라짐' 경보가 잘못 울림)
        r = Runner()
        r.run(5, cup())
        for _ in range(10):
            r.run(1, Detection('mouse', (101, 102, 201, 221), 0.4))
            r.run(1, cup())
        r.run(10, Detection('mouse', CUP_A, 0.4))                  # 1.5초 동안 계속 mouse 로만 나와도
        self.assertEqual(r.log, [(APPEAR, 'cup #1')])
        r.run(20)
        self.assertEqual(r.log, [(APPEAR, 'cup #1'), (DISAPPEAR, 'cup #1')])

    def test_two_labels_on_one_object_make_one_event(self):
        # 한 물건에 cup 과 mouse 상자가 같이 나오는 경우 : 나타남은 한 번만
        r = Runner()
        r.run(10, cup(), Detection('mouse', (102, 100, 202, 222), 0.3))
        self.assertEqual(r.log, [(APPEAR, 'cup #1')])
        self.assertEqual([t.label for t in r.tracker.tracks], ['cup'])

    def test_small_object_on_top_is_separate(self):
        # 책 위에 올린 휴대폰처럼 겹쳐도 크기가 다르면(IoU 작음) 다른 물건
        r = Runner()
        book = Detection('book', (100, 100, 500, 400), 0.9)
        r.run(5, book)
        r.run(5, book, phone((150, 150, 230, 300)))
        self.assertEqual(r.log, [(APPEAR, 'book #1'), (APPEAR, 'cell phone #1')])

    def test_weak_detection_keeps_present_object(self):
        # 위에서 본 컵처럼 신뢰도가 0.25 아래로 내려가도, 있던 물건이면 이어 감 (사라짐 오경보 방지)
        r = Runner()
        r.run(5, cup())
        r.run(20, cup(conf=0.15))
        self.assertEqual(r.log, [(APPEAR, 'cup #1')])
        r.run(20)
        self.assertEqual(r.log, [(APPEAR, 'cup #1'), (DISAPPEAR, 'cup #1')])

    def test_weak_detection_never_creates_object(self):
        r = Runner()
        r.run(20, cup(conf=0.2))
        self.assertEqual((r.log, r.tracker.tracks), ([], []))

    def test_candidate_needs_strong_detections(self):
        # 후보는 강한 상자로만 이어짐 : 한 번 강하게 잡힌 뒤 약하게만 나오면 버림
        r = Runner()
        r.run(1, cup())
        r.run(5, cup(conf=0.2))
        self.assertEqual((r.log, r.tracker.tracks), ([], []))

    def test_person_never_merged_with_objects(self):
        r = Runner()
        r.run(5, Detection('person', CUP_A, 0.9))
        r.run(5, Detection('person', CUP_A, 0.9), cup())
        self.assertEqual(r.log, [(APPEAR, 'person #1'), (APPEAR, 'cup #1')])


class DisappearTests(unittest.TestCase):
    # F1 : 사라짐 판단

    def test_disappears_after_2_seconds(self):
        r = Runner()
        r.run(5, phone())
        last_seen = r.t - FRAME
        r.run(13)                           # 1.95초 : 아직 있음
        self.assertEqual(len(r.log), 1)
        r.run(1)
        self.assertEqual(r.log[-1], (DISAPPEAR, 'cell phone #1'))
        self.assertEqual(r.tracker.tracks, [])
        self.assertGreaterEqual(r.t - FRAME - last_seen, 2.0)

    def test_disappear_keeps_last_seen_image(self):
        tracker = ObjectTracker()
        t = 0.0
        for _ in range(5):
            tracker.update([phone()], t, image=f'img{t:.2f}')
            t += FRAME
        last = f'img{t - FRAME:.2f}'
        changes = []
        while not changes:
            changes = tracker.update([], t, image='empty')
            t += FRAME
        self.assertEqual(changes[0].track.last_image, last)

    def test_needs_minimum_missed_frames(self):
        # 영상이 끊겨 프레임 간격이 길어도 최소 3프레임은 연속으로 안 보여야 사라짐
        tracker = ObjectTracker()
        for t in (0.0, 0.2, 0.4, 0.6):
            tracker.update([cup()], t)
        self.assertEqual(tracker.update([], 5.0), [])
        self.assertEqual(tracker.update([], 6.0), [])
        self.assertEqual(tracker.update([], 7.0)[0].kind, DISAPPEAR)


class RealDeskTests(unittest.TestCase):
    """직접 찍은 책상 영상에서 본 경우들"""

    def test_hand_covering_object_is_not_disappear(self):
        # 손(사람 상자)이 컵을 3초 덮어도 사라짐이 아님, 손이 치워진 뒤 2초가 지나야 사라짐
        r = Runner()
        r.run(5, cup())
        hand = Detection('person', (50, 50, 300, 300), 0.5)
        r.run(20, hand)
        self.assertEqual(r.log, [(APPEAR, 'cup #1'), (APPEAR, 'person #1')])
        r.run(3, cup())
        self.assertNotIn((DISAPPEAR, 'cup #1'), r.log)
        r.run(20, hand)
        r.run(20)
        self.assertIn((DISAPPEAR, 'cup #1'), r.log)

    def test_second_box_on_same_object_is_not_new_object(self):
        # 손에 반쯤 가려진 책을 YOLO 가 상자 두 개로 내도 책 #2 가 생기지 않음
        book = Detection('book', (100, 100, 300, 400), 0.8)
        part = Detection('book', (150, 200, 280, 390), 0.6)
        r = Runner()
        r.run(5, book)
        r.run(10, book, part)
        self.assertEqual(r.log, [(APPEAR, 'book #1')])

    def test_label_with_higher_score_wins_at_same_spot(self):
        # 같은 자리에서 remote(약함)와 mouse(강함)가 같이 잡히면 신뢰도 합이 큰 mouse 로 확정
        r = Runner()
        r.run(1, Detection('remote', CUP_A, 0.3))
        r.run(6, Detection('remote', CUP_A, 0.3), Detection('mouse', CUP_A, 0.8))
        self.assertEqual(r.log, [(APPEAR, 'mouse #1')])


if __name__ == '__main__':
    unittest.main()
