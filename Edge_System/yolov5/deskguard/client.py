"""DeskGuard 서버 REST API (요구조건 1-4 : 게시를 위한 HTTP Restful API 사용)

    POST /api-token-auth/            아이디·비밀번호 -> 토큰 (강의 코드와 같음)
    POST /api_root/devices/heartbeat/  살아 있음 알림, 응답으로 감시 모드·감시할 물건·사람 흐림 설정 (F2)
    POST /api_root/events/           나타남·사라짐 이벤트 + 사진 (multipart)
"""
import requests


class ServerError(Exception):
    """서버가 2xx 가 아닌 응답을 준 경우 (status = HTTP 상태 코드)"""

    def __init__(self, status, body):
        super().__init__(f'HTTP {status}: {body[:200]}')
        self.status = status


class DeskGuardClient:

    def __init__(self, host, username, password, device_name, session, timeout=10, http=None):
        self.host = host.rstrip('/')
        self.username = username
        self.password = password
        self.device_name = device_name
        self.session = session
        self.timeout = timeout
        self.http = http or requests.Session()
        self.token = ''
        self.device_id = None

    def login(self):
        res = self.http.post(self.host + '/api-token-auth/',
                             data={'username': self.username, 'password': self.password}, timeout=self.timeout)
        self._check(res)
        self.token = res.json()['token']
        return self.token

    def headers(self):
        # 강의 코드처럼 "JWT <토큰>" (서버는 Token / JWT 둘 다 받음)
        return {'Authorization': 'JWT ' + self.token, 'Accept': 'application/json'}

    def heartbeat(self, fps=None):
        data = {'name': self.device_name, 'session': self.session}
        if fps is not None:
            data['fps'] = round(fps, 1)
        res = self._post('/api_root/devices/heartbeat/', data=data)
        config = res.json()
        self.device_id = config['id']
        return config

    def post_event(self, event):
        """event : changedetection.EdgeEvent (jpeg 바이트 포함). 서버가 저장한 이벤트(JSON)를 돌려줌"""
        if self.device_id is None:
            self.heartbeat()
        data = {
            'device': self.device_id,
            'kind': event.kind,
            'label': event.label,
            'track_id': event.track_id,
            'title': event.title,
            'created': event.created.isoformat(),
            'session': self.session,
            'confidence': round(event.confidence, 3),
        }
        if event.seen_at is not None:
            data['seen_at'] = event.seen_at.isoformat()
        if event.box:
            data['box'] = ','.join(str(int(v)) for v in event.box)
        files = {'image': (event.file_name, event.jpeg, 'image/jpeg')}
        return self._post('/api_root/events/', data=data, files=files).json()

    def _post(self, path, data=None, files=None):
        if not self.token:
            self.login()
        res = self.http.post(self.host + path, data=data, files=files, headers=self.headers(), timeout=self.timeout)
        if res.status_code == 401:          # 토큰이 바뀐 경우 한 번 다시 로그인
            self.login()
            res = self.http.post(self.host + path, data=data, files=files, headers=self.headers(),
                                 timeout=self.timeout)
        self._check(res)
        return res

    @staticmethod
    def _check(res):
        if not 200 <= res.status_code < 300:
            raise ServerError(res.status_code, res.text)
