"""DeskGuard 엣지 : 책상 위 물건이 나타나거나 사라지면 사진과 함께 서버에 게시

강의자료 ch08 p8~10 changedetection.py (ChangeDetection 클래스, add() 를 detect.py 에서 프레임마다 호출)
구조는 그대로 두고 안을 다시 작성했다.

    강의 코드                                   DeskGuard
    종류별 0/1 비교 (같은 종류는 하나로 봄)       물건마다 번호를 붙여 추적 (deskguard/tracker.py)
    새로 나타난 것만 게시                        나타남 + 사라짐 (사라짐 사진은 마지막으로 보인 모습)   F1
    감시할 물체는 --classes 로 고정              앱에서 바꾼 감시 물건·모드를 5초 안에 반영 (heartbeat)  F2
    사진 그대로 게시                             재실 모드에서는 사람을 흐리게 해서 게시                 F3
    루프 안에서 requests.post (느리면 멈춤)       통신 스레드가 보내고, 실패하면 다시 보냄 (deskguard/uplink.py)

환경변수 (값은 저장소에 올리지 않음)
    DESKGUARD_HOST       서버 주소 (기본 http://127.0.0.1:8000)
    DESKGUARD_USER       서버 계정
    DESKGUARD_PASSWORD   비밀번호
    DESKGUARD_DEVICE     책상 카메라 이름 (기본 my-desk, 처음 heartbeat 때 서버에 자동 등록)
    DESKGUARD_TAG        제목 끝에 붙일 식별 문자열 (예: 0399)
    DESKGUARD_NEW_CONF   새 물건으로 볼 최소 신뢰도 (기본 0.25 = 강의 코드 기준)
    DESKGUARD_KEEP_CONF  이미 있는 물건을 이어 갈 최소 신뢰도 (기본 0.1, detect.py --conf-thres 기본값도 0.1)
    DESKGUARD_REALTIME   1 이면 영상 파일을 실제 시간 속도로 처리 (기본 1, 웹캠처럼 동작 : 시연·알림 지연 측정용)
    DESKGUARD_COMPARE    ch08 이면 강의 코드 방식으로 실행 (적용 전 측정용, ch08_changedetection.py)
"""
import os
import pathlib
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

import cv2

from deskguard import drawing
from deskguard.client import DeskGuardClient
from deskguard.tracker import APPEAR, DISAPPEAR, Detection, ObjectTracker
from deskguard.uplink import Uplink, stamp

EVENT_WIDTH = 960           # 이벤트 사진 가로 크기 (02의 320 은 앱에서 너무 흐렸음)
DEFAULT_WATCH = ['cell phone', 'laptop', 'book', 'cup', 'bottle', 'mouse', 'keyboard', 'backpack', 'handbag',
                 'remote']
KIND_KO = {APPEAR: '나타남', DISAPPEAR: '사라짐'}


@dataclass
class EdgeEvent:
    kind: str
    label: str
    track_id: int
    title: str
    created: datetime
    seen_at: datetime
    confidence: float
    jpeg: bytes
    file_name: str
    box: tuple = None       # 사진 속 물건 위치 (x1, y1, x2, y2) : 서버가 목록용 사진을 이 부분만 잘라 만듦


def env_float(name, default):
    return float(os.environ.get(name, default))


class ChangeDetection:

    def __init__(self, names, client=None, uplink=None, log=print):
        self.names = names
        self.log = log
        self.tag = os.environ.get('DESKGUARD_TAG', '')
        self.keep_conf = env_float('DESKGUARD_KEEP_CONF', 0.1)
        self.tracker = ObjectTracker(appear_seconds=env_float('DESKGUARD_APPEAR_SECONDS', 0.4),
                                     disappear_seconds=env_float('DESKGUARD_DISAPPEAR_SECONDS', 2.0),
                                     iou_threshold=env_float('DESKGUARD_IOU', 0.3),
                                     new_conf=env_float('DESKGUARD_NEW_CONF', 0.25))
        # 엣지를 켤 때마다 새 실행 번호 (서버 현황은 지금 실행의 물건만 보여줌)
        self.session = datetime.now().strftime('%Y%m%d-%H%M%S-') + uuid.uuid4().hex[:4]
        self.client = client or DeskGuardClient(
            host=os.environ.get('DESKGUARD_HOST', 'http://127.0.0.1:8000'),
            username=os.environ.get('DESKGUARD_USER', ''),
            password=os.environ.get('DESKGUARD_PASSWORD', ''),
            device_name=os.environ.get('DESKGUARD_DEVICE', 'my-desk'),
            session=self.session)
        self.uplink = uplink or Uplink(self.client, log=log)

        # 기본 설정 -> 서버에 저장된 설정으로 바꿈
        self.mode, self.watch, self.blur = 'home', set(DEFAULT_WATCH), True
        self.config = None
        self.client.login()
        self.log(f'[{stamp()}] 로그인 : {self.client.username} @ {self.client.host} (토큰 {self.client.token[:6]}...)')
        self.log(f'[{stamp()}] 판단 기준 - 나타남 {self.tracker.appear_seconds}초 / 사라짐 {self.tracker.disappear_seconds}초'
                 f' / 새 물건 신뢰도 {self.tracker.new_conf} 이상, 있던 물건 유지 {self.keep_conf} 이상')
        self.uplink.set_config(self.client.heartbeat())
        self.apply_config(self.uplink.get_config())
        self.uplink.start()

        self.frames = 0
        self.fps_started = time.monotonic()
        self.scale = 1.0
        self.realtime = os.environ.get('DESKGUARD_REALTIME', '1') == '1'
        self.video_start = None
        self.sleep = time.sleep

    # ---------- F2 : 서버(앱)에서 바꾼 설정 반영 ----------
    def apply_config(self, config):
        if config is None or config is self.config:
            return
        mode, watch, blur = config['mode'], set(config['watch_labels']), config['blur_person']
        if self.config is None:
            self.log(f'[{stamp()}] 책상 카메라 "{config["name"]}" (번호 {config["id"]}) 실행 {self.session}')
        changes = []
        if self.config is None or mode != self.mode:
            changes.append('감시 모드 ' + ('외출 (사라지면 경보)' if mode == 'away' else '재실 (기록만)'))
        if self.config is None or watch != self.watch:
            changes.append(f'감시할 물건 {len(watch)}종 : ' + ', '.join(sorted(watch)))
        if self.config is None or blur != self.blur:
            changes.append('재실 모드 사람 흐림 ' + ('켬' if blur else '끔'))
        if changes:
            self.log(f'[{stamp()}] 설정 반영 - ' + ' / '.join(changes))
        removed = self.watch - watch
        self.mode, self.watch, self.blur, self.config = mode, watch, blur, config
        # 감시 목록에서 빠진 물건은 추적을 그만둠 (사라짐 경보가 잘못 나가지 않게)
        if removed:
            self.tracker.tracks = [t for t in self.tracker.tracks if t.label not in removed]

    # ---------- detect.py 에서 프레임마다 호출 ----------
    def add(self, names, det, save_dir, im0, now=None):
        """det : N x 6 (x1, y1, x2, y2, conf, cls) - im0 좌표, im0 : 상자를 그리기 전 원본 프레임"""
        if now is None:
            now = time.monotonic()          # 웹캠 : 실제 시각
        elif self.realtime:
            self._pace(now)                 # 영상 파일 : 영상 속 시각에 맞춰 기다림
        self.apply_config(self.uplink.get_config())
        self._count_fps()

        detections, people = [], []
        for *xyxy, conf, cls in det:
            if conf < self.keep_conf:
                continue
            label = names[int(cls)]
            box = tuple(float(v) for v in xyxy)
            if label == 'person':
                people.append(box)
            if label in self.watch or label == 'person':
                detections.append(Detection(label, box, float(conf)))

        small, self.scale = drawing.resize_width(im0, EVENT_WIDTH)
        changes = self.tracker.update(detections, now, image=(small, people))
        for change in changes:
            self._handle(change, now, save_dir)
        return changes

    def annotate(self, im0, now=None):
        """실행 창에 물건 번호·상태를 그림 (YOLO 상자 위에)"""
        now = time.monotonic() if now is None else now
        drawing.draw_tracks(im0, self.tracker.tracks, now, self.tracker.disappear_seconds)
        head = (f'DeskGuard  mode: {self.mode.upper()}  watching: {len(self.watch)}  '
                f'present: {len(self.tracker.present_tracks())}')
        cv2.putText(im0, head, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(im0, head, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
        return im0

    def close(self):
        self.uplink.stop()

    def _pace(self, video_time):
        """영상 파일을 실제 시간 속도로 (빠른 컴퓨터에서는 3분 영상이 몇십 초에 끝나서 알림 지연을 잴 수 없었음)"""
        if self.video_start is None:
            self.video_start = time.monotonic() - video_time
        wait = self.video_start + video_time - time.monotonic()
        if wait > 0:
            self.sleep(wait)

    def _count_fps(self):
        self.frames += 1
        elapsed = time.monotonic() - self.fps_started
        if elapsed >= 5:
            self.uplink.fps = self.frames / elapsed
            self.frames, self.fps_started = 0, time.monotonic()

    def _handle(self, change, now, save_dir):
        track = change.track
        if track.label == 'person' and (change.kind != APPEAR or self.mode != 'away'):
            return      # 사람은 외출 모드에서 나타났을 때만 알림 (재실 모드에서는 본인이라 보내지 않음)

        created = datetime.now().astimezone()
        seen_at = None
        if change.kind == DISAPPEAR:
            seen_at = created - timedelta(seconds=now - track.last_time)
        title = f'{track.label} #{track.number} {KIND_KO[change.kind]}' + (f' ({self.tag})' if self.tag else '')

        # 나타남 : 지금 프레임, 사라짐 : 마지막으로 보인 프레임
        image, people = track.last_image
        if self.mode == 'home' and self.blur:
            image = drawing.blur_people(image, [drawing.scale_box(b, self.scale) for b in people])   # F3
        color = drawing.GREEN if change.kind == APPEAR else drawing.RED
        # 사진 아래 글씨는 OpenCV 기본 글꼴이라 한글이 ??? 로 나옴 -> 영어로
        footer = (f'{track.name} {change.kind}' + (f' ({self.tag})' if self.tag else '')
                  + f'  {created:%Y-%m-%d %H:%M:%S}' + (f'  last seen {seen_at:%H:%M:%S}' if seen_at else ''))
        box = drawing.scale_box(track.box, self.scale)
        picture = drawing.event_picture(image, box, track.name, color, footer)
        jpeg = cv2.imencode('.jpg', picture, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes()
        file_name = f'{created:%H%M%S}_{track.label.replace(" ", "_")}_{track.number}_{change.kind}.jpg'

        if save_dir is not None:    # 강의 코드처럼 runs/detect/expN/detected/년/월/일 에도 저장
            folder = pathlib.Path(save_dir) / 'detected' / f'{created:%Y}' / f'{created:%m}' / f'{created:%d}'
            folder.mkdir(parents=True, exist_ok=True)
            (folder / file_name).write_bytes(jpeg)

        last = f' (마지막 {seen_at:%H:%M:%S})' if seen_at else ''
        self.log(f'[{stamp()}] {KIND_KO[change.kind]} {track.name}{last} -> 서버로 보냄')
        self.uplink.submit(EdgeEvent(change.kind, track.label, track.number, title, created, seen_at,
                                     track.conf, jpeg, file_name, box))


def create_change_detection(names):
    """detect.py 에서 부름. DESKGUARD_COMPARE=ch08 이면 강의 코드 방식 (적용 전 측정용)"""
    if os.environ.get('DESKGUARD_COMPARE') == 'ch08':
        from ch08_changedetection import Ch08ChangeDetection
        return Ch08ChangeDetection(names)
    return ChangeDetection(names)
