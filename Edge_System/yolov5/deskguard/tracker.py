"""물건 추적 (요구조건 1-3 대체 : 한 종류의 객체를 동일한 객체로 보는 Change Detection)

강의 코드(ch08)는 프레임마다 '종류별로 있다(1)/없다(0)' 만 비교해서
- 같은 종류가 두 개 있으면 구분하지 못하고 (컵 2개 중 1개를 치워도 변화 없음)
- 한두 프레임 놓쳤다가 다시 잡히면 같은 물건이 또 '새로 나타남' 으로 게시되었다.

여기서는 YOLO 검출 상자를 이전 프레임의 물건과 IoU(겹치는 정도)로 이어 붙여서
같은 물건이면 같은 번호(cup #1, cup #2)를 유지한다.

물건 하나의 상태
    후보(candidate) --APPEAR 시간 동안 연속으로 보임--> 있음(present) : 'appear' 이벤트, 번호 확정
    후보 --한 번이라도 놓침--> 버림 (오검출)
    있음 --DISAPPEAR 시간 동안 연속으로 안 보임--> 사라짐 : 'disappear' 이벤트 (F1)
    있음 --잠깐 가려졌다 다시 보임(IoU >= 기준)--> 같은 번호 유지, 이벤트 없음
    있음 --사람(손) 상자에 가려져 안 보임--> 가려진 동안은 사라짐 시간을 세지 않음 (손이 치워진 뒤 2초)
    있음 --같은 자리에서 종류만 바뀌어 검출(컵 <-> 마우스)--> 같은 물건으로 봄, 이벤트 없음

신뢰도는 두 기준을 쓴다 (ByteTrack 방식)
    new_conf 이상인 상자만 새 물건(후보)이 될 수 있고,
    그보다 낮은 상자는 이미 '있음'인 물건을 이어 가는 데만 쓴다.
    (위에서 내려다본 컵처럼 신뢰도가 0.25 근처를 오가면 강의 기준만으로는 2초 넘게 끊겨 사라짐 오경보가 났음)

시간은 웹캠이면 실제 시각, 영상 파일이면 영상 속 시각을 쓴다.
(02에서는 프레임 수로 셌는데, 컴퓨터 속도에 따라 1프레임 시간이 달라져서 초 단위로 바꿈)
"""
from dataclasses import dataclass, field

APPEAR = 'appear'
DISAPPEAR = 'disappear'


@dataclass(eq=False)
class Detection:
    label: str
    box: tuple          # (x1, y1, x2, y2) 픽셀 좌표
    conf: float


@dataclass(eq=False)       # numpy 사진을 들고 있어서 비교는 '같은 객체인지'로만
class Track:
    label: str
    box: tuple
    conf: float
    first_time: float           # 처음 보인 시각
    last_time: float            # 마지막으로 보인 시각
    covered_time: float = None  # 사람(손)에 가려져 있던 마지막 시각 (이 동안은 사라짐 시간을 세지 않음)
    number: int = 0             # 같은 종류 안의 번호 (있음으로 확정될 때 붙임, 후보는 0)
    hits: int = 1               # 연속으로 보인 프레임 수
    misses: int = 0             # 연속으로 안 보인 프레임 수
    present: bool = False
    score: float = 0.0          # 이어 붙은 상자들의 신뢰도 합 (같은 자리 후보끼리 종류를 고를 때)
    last_image: object = field(default=None, repr=False)   # 마지막으로 보인 프레임 (사라짐 사진용)

    @property
    def name(self):
        return f'{self.label} #{self.number}'


@dataclass(eq=False)
class Change:
    kind: str                   # APPEAR / DISAPPEAR
    track: Track
    time: float                 # 판단한 시각


def iou(a, b):
    """두 상자가 겹치는 정도 (0~1)"""
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


class ObjectTracker:

    def __init__(self, appear_seconds=0.4, disappear_seconds=2.0, iou_threshold=0.3,
                 min_appear_frames=3, min_disappear_frames=3, reattach_iou=0.1, relabel_iou=0.5, new_conf=0.25):
        self.appear_seconds = appear_seconds
        self.disappear_seconds = disappear_seconds
        self.iou_threshold = iou_threshold
        self.min_appear_frames = min_appear_frames          # 시간이 지나도 최소 이만큼은 연속으로 보여야 함
        self.min_disappear_frames = min_disappear_frames
        self.reattach_iou = reattach_iou                    # 안 보이던 물건을 다시 붙일 때 기준 (조금 움직인 경우)
        self.relabel_iou = relabel_iou                      # 종류만 바뀌어 검출된 것을 같은 물건으로 볼 기준
        self.new_conf = new_conf                            # 새 물건이 되려면 이 신뢰도 이상
        self.tracks = []
        self.counters = {}                                  # 종류별 마지막 번호

    def present_tracks(self):
        return [t for t in self.tracks if t.present]

    def update(self, detections, now, image=None):
        """이번 프레임의 검출 결과로 물건 상태를 갱신하고 생긴 변화(나타남/사라짐)를 돌려줌"""
        changes = []
        strong = [d for d in detections if d.conf >= self.new_conf]
        weak = [d for d in detections if d.conf < self.new_conf]
        matched_tracks, matched_dets = self._match(strong)
        # 약한 상자는 아직 못 찾은 '있음' 물건에만 이어 붙임
        weak_tracks, weak_dets = self._match(weak, present_only=True, taken=matched_tracks)
        matched_tracks += weak_tracks
        matched_dets += weak_dets

        for track, det in zip(matched_tracks, matched_dets):
            track.box, track.conf = det.box, det.conf
            track.score += det.conf
            track.hits += 1
            track.misses = 0
            track.last_time = now
            if track.present:
                track.last_image = image
            elif (now - track.first_time >= self.appear_seconds and track.hits >= self.min_appear_frames):
                if self._duplicate(track):
                    self.tracks.remove(track)               # 같은 물건이 다른 종류로도 잡힌 후보
                    continue
                if self._outvoted(track):
                    continue                                # 같은 자리 다른 종류 후보가 더 확실하면 그쪽이 확정되길 기다림
                self._confirm(track, image)
                changes.append(Change(APPEAR, track, now))

        people = [d.box for d in detections if d.label == 'person']
        for track in [t for t in self.tracks if t not in matched_tracks]:
            track.hits = 0
            track.misses += 1
            if not track.present:
                self.tracks.remove(track)                   # 후보가 끊기면 오검출로 보고 버림
                continue
            if track.label != 'person' and any(_center_inside(track.box, p) for p in people):
                track.covered_time = now                    # 손에 가려진 동안은 사라진 게 아님
            since = now - max(track.last_time, track.covered_time or track.last_time)
            if since >= self.disappear_seconds and track.misses >= self.min_disappear_frames:
                self.tracks.remove(track)
                changes.append(Change(DISAPPEAR, track, now))

        for det in strong:
            if det not in matched_dets and not self._duplicate(det):
                track = Track(det.label, det.box, det.conf, first_time=now, last_time=now, score=det.conf)
                self.tracks.append(track)
                if self.appear_seconds <= 0 and self.min_appear_frames <= 1:
                    self._confirm(track, image)
                    changes.append(Change(APPEAR, track, now))
        return changes

    def _duplicate(self, item):
        """이미 '있음'인 물건과 같은 자리
        - 다른 종류인데 IoU >= relabel_iou : YOLO 가 한 물건을 두 종류로 같이 낸 경우
        - 같은 종류인데 한쪽 중심이 다른 쪽 상자 안 : 한 물건을 상자 두 개로 낸 경우 (손에 반쯤 가려진 책)
        """
        if item.label == 'person':
            return False
        for t in self.tracks:
            if not t.present or t is item or t.label == 'person':
                continue
            if t.label != item.label and iou(t.box, item.box) >= self.relabel_iou:
                return True
            if t.label == item.label and (_center_inside(item.box, t.box) or _center_inside(t.box, item.box)):
                return True
        return False

    def _outvoted(self, track):
        """같은 자리에 다른 종류 후보가 있고 그쪽 신뢰도 합이 더 크면 True
        (손으로 컵을 놓는 순간 remote 로 먼저 잡혀 컵이 remote #1 로 굳어지던 문제)"""
        if track.label == 'person':
            return False
        return any(not t.present and t is not track and t.label not in (track.label, 'person')
                   and iou(t.box, track.box) >= self.relabel_iou and t.score > track.score for t in self.tracks)

    def _confirm(self, track, image):
        self.counters[track.label] = self.counters.get(track.label, 0) + 1
        track.number = self.counters[track.label]
        track.present = True
        track.last_image = image

    def _match(self, detections, present_only=False, taken=()):
        """같은 종류끼리 IoU 가 큰 쌍부터 이어 붙임 (탐욕적 매칭)

        1단계 : 모든 물건과 IoU >= iou_threshold
        2단계 : 1단계에서 못 찾은 '있음' 물건(손에 가려졌다가 조금 움직여 다시 보이는 경우)은
                IoU >= reattach_iou 이거나 새 상자 중심이 원래 상자 안에 있으면 같은 물건으로 봄
                (이걸 안 하면 살짝 옮긴 물건이 새 번호로 또 '나타남' 이 됨)
        3단계 : 그래도 못 찾은 '있음' 물건은 종류가 달라도 IoU >= relabel_iou 이면 같은 물건
                (YOLO 가 컵을 마우스로 번갈아 판단하면 컵이 '사라짐' 경보가 잘못 울렸음, 사람은 제외)
        """
        matched_tracks, matched_dets = [], []
        used_tracks = {ti for ti, t in enumerate(self.tracks) if (present_only and not t.present) or t in taken}
        used_dets = set()

        def assign(candidates, accept, same_label=True):
            pairs = []
            for ti in candidates:
                track = self.tracks[ti]
                for di, det in enumerate(detections):
                    if di not in used_dets and (det.label == track.label or not same_label):
                        score = iou(track.box, det.box)
                        if accept(track, det, score):
                            pairs.append((score, ti, di))
            pairs.sort(key=lambda p: (-p[0], p[1], p[2]))
            for score, ti, di in pairs:
                if ti in used_tracks or di in used_dets:
                    continue
                used_tracks.add(ti)
                used_dets.add(di)
                matched_tracks.append(self.tracks[ti])
                matched_dets.append(detections[di])

        assign([ti for ti in range(len(self.tracks)) if ti not in used_tracks],
               lambda t, d, score: score >= self.iou_threshold)
        assign([ti for ti, t in enumerate(self.tracks) if t.present and ti not in used_tracks],
               lambda t, d, score: score >= self.reattach_iou or _center_inside(d.box, t.box))
        assign([ti for ti, t in enumerate(self.tracks) if t.present and ti not in used_tracks and t.label != 'person'],
               lambda t, d, score: d.label != 'person' and score >= self.relabel_iou, same_label=False)
        return matched_tracks, matched_dets


def _center_inside(box, outer):
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return outer[0] <= cx <= outer[2] and outer[1] <= cy <= outer[3]
