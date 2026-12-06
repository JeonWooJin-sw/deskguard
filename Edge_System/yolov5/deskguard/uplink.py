"""서버 통신 전용 스레드

강의 코드는 검출 루프 안에서 requests.post 를 바로 불러서, 서버(PythonAnywhere)가 느리면
그동안 다음 프레임 처리가 멈췄다. 여기서는 이벤트를 큐에 넣기만 하고 이 스레드가 보낸다.

- 5초마다 heartbeat -> 응답으로 받은 설정(감시 모드, 감시할 물건, 사람 흐림)을 저장 (F2)
- 전송에 실패하면(네트워크 끊김, 서버 5xx) 버리지 않고 남겨 두었다가 다시 보냄
- 400 처럼 다시 보내도 안 되는 요청은 기록만 하고 버림
"""
import queue
import threading
import time
from collections import deque
from datetime import datetime

from .client import ServerError


def stamp():
    return datetime.now().strftime('%H:%M:%S')


class Uplink:

    def __init__(self, client, heartbeat_interval=5.0, retry_interval=5.0, max_pending=200, log=print,
                 clock=time.monotonic):
        self.client = client
        self.heartbeat_interval = heartbeat_interval
        self.retry_interval = retry_interval
        self.max_pending = max_pending
        self.log = log
        self.clock = clock
        self.queue = queue.Queue()
        self.pending = deque()
        self.config = None
        self.fps = None
        self.sent = 0
        self.dropped = 0
        self.next_heartbeat = 0.0
        self.retry_at = 0.0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None

    # ---------- 검출 루프(메인 스레드)에서 부름 ----------
    def submit(self, event):
        self.queue.put(event)

    def get_config(self):
        with self._lock:
            return self.config

    def set_config(self, config):
        with self._lock:
            self.config = config

    def start(self):
        self._thread = threading.Thread(target=self._run, name='deskguard-uplink', daemon=True)
        self._thread.start()

    def stop(self, timeout=10.0):
        """프로그램을 끝낼 때 남은 이벤트를 최대 timeout 초 동안 보내 봄"""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout)
        if self.pending or not self.queue.empty():
            self.log(f'[{stamp()}] 보내지 못한 이벤트 {len(self.pending) + self.queue.qsize()}건 (서버 연결 확인 필요)')

    # ---------- 통신 스레드 ----------
    def _run(self):
        while not self._stop.is_set():
            self.step(wait=0.2)
        self.step(wait=0)       # 마지막으로 한 번 더 보냄

    def step(self, wait=0.0):
        """한 바퀴 : heartbeat 할 때가 됐으면 하고, 큐에 들어온 이벤트를 꺼내 보냄"""
        now = self.clock()
        if now >= self.next_heartbeat:
            self.next_heartbeat = now + self.heartbeat_interval
            self._heartbeat()
        try:
            self._keep(self.queue.get(timeout=wait) if wait else self.queue.get_nowait())
            while True:
                self._keep(self.queue.get_nowait())
        except queue.Empty:
            pass
        self._flush()

    def _keep(self, event):
        if len(self.pending) >= self.max_pending:
            self.pending.popleft()
            self.dropped += 1
        self.pending.append(event)

    def _heartbeat(self):
        try:
            self.set_config(self.client.heartbeat(self.fps))
        except Exception as e:   # 네트워크 오류도 프로그램을 멈추지 않고 다음 heartbeat 때 다시 시도
            self.log(f'[{stamp()}] heartbeat 실패 : {e}')

    def _flush(self):
        if self.clock() < self.retry_at:
            return
        while self.pending:
            event = self.pending[0]
            try:
                saved = self.client.post_event(event)
            except ServerError as e:
                if 400 <= e.status < 500:
                    self.pending.popleft()
                    self.dropped += 1
                    self.log(f'[{stamp()}] 서버가 거절해서 버림 : {event.title} ({e})')
                    continue
                self._wait_retry(event, e)
                return
            except Exception as e:      # 연결 실패, 시간 초과
                self._wait_retry(event, e)
                return
            self.pending.popleft()
            self.sent += 1
            alert = ' ★경보' if saved.get('is_alert') else ''
            self.log(f'[{stamp()}] 서버 저장 #{saved.get("id")} {event.title}{alert}')

    def _wait_retry(self, event, error):
        self.retry_at = self.clock() + self.retry_interval
        self.log(f'[{stamp()}] 전송 실패, {self.retry_interval:.0f}초 뒤 다시 보냄 ({len(self.pending)}건 대기) : '
                 f'{event.title} - {error}')
