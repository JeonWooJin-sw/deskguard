"""비교용 : 강의자료 ch08 p8~10 changedetection.py 방식 그대로 (적용 전 측정에만 씀)

    DESKGUARD_COMPARE=ch08 python detect.py --source <웹캠 또는 직접 찍은 영상>

같은 입력으로 강의 방식과 DeskGuard 방식을 돌려 게시물 수를 비교하려고 남겨 둔 것.
강의 코드에서 바꾼 곳
- 서버 주소·계정·비밀번호는 코드에 적지 않고 DESKGUARD_HOST / USER / PASSWORD 환경변수로 받음
- 제목 뒤에 DESKGUARD_TAG(학번 뒤 4자리)를 붙임 (보고서 작성 규칙)
- detect.py 에서 넘겨주는 값이 0/1 목록이 아니라 검출 상자라서, 여기서 0/1 목록으로 바꿔서 씀
- 몇 번째 게시인지 터미널에 출력 (측정용)
- detect.py 의 --conf-thres 기본값을 0.1 로 낮췄으므로 여기서 강의 기준 0.25 로 다시 거름
"""
import os
import pathlib
import time
from datetime import datetime

import cv2
import requests

LECTURE_CONF = 0.25     # 강의 코드 detect.py 의 conf_thres 기본값


class Ch08ChangeDetection:
    result_prev = []
    HOST = os.environ.get('DESKGUARD_HOST', 'http://127.0.0.1:8000')
    username = os.environ.get('DESKGUARD_USER', '')
    password = os.environ.get('DESKGUARD_PASSWORD', '')
    tag = os.environ.get('DESKGUARD_TAG', '')
    token = ''
    title = ''
    text = ''

    def __init__(self, names):
        self.result_prev = [0 for i in range(len(names))]
        self.posted = 0
        self.started = time.monotonic()
        res = requests.post(self.HOST + '/api-token-auth/', {
            'username': self.username,
            'password': self.password,
        })
        res.raise_for_status()
        self.token = res.json()['token']  # 토큰 저장
        print('[ch08 강의 코드 방식] 토큰', self.token[:6] + '...')

    def add(self, names, det, save_dir, image, now=None):
        detected_current = [0 for i in range(len(names))]
        for *xyxy, conf, cls in det:
            if conf < LECTURE_CONF:     # detect.py 기본값을 0.1 로 낮췄으므로 강의 기준(0.25)으로 다시 거름
                continue
            detected_current[int(cls)] = 1

        self.title = ''
        self.text = ''
        change_flag = 0  # 변화 감지 플래그
        i = 0
        while i < len(self.result_prev):
            if self.result_prev[i] == 0 and detected_current[i] == 1:
                change_flag = 1
                self.title = names[i]
                self.text += names[i] + ", "
            i += 1

        self.result_prev = detected_current[:]  # 객체 검출 상태 저장

        if change_flag == 1:
            self.send(save_dir, image)
        return []

    def annotate(self, im0, now=None):
        return im0

    def close(self):
        pass

    def send(self, save_dir, image):
        now = datetime.now()
        save_path = os.getcwd() / save_dir / 'detected' / str(now.year) / str(now.month) / str(now.day)
        pathlib.Path(save_path).mkdir(parents=True, exist_ok=True)
        full_path = save_path / '{0}-{1}-{2}-{3}.jpg'.format(now.hour, now.minute, now.second, now.microsecond)
        dst = cv2.resize(image, dsize=(320, 240), interpolation=cv2.INTER_AREA)
        cv2.imwrite(full_path, dst)

        headers = {'Authorization': 'JWT ' + self.token, 'Accept': 'application/json'}
        title = self.title + (f' ({self.tag})' if self.tag else '')
        data = {
            'title': title,
            'text': self.text,
            'created_date': now.astimezone().isoformat(),
            'published_date': now.astimezone().isoformat(),
        }
        with open(full_path, 'rb') as f:
            res = requests.post(self.HOST + '/api_root/Post/', data=data, files={'image': f}, headers=headers)
        self.posted += 1
        elapsed = time.monotonic() - self.started
        print(f'[{now:%H:%M:%S}] 게시 {self.posted}번째 ({elapsed:.0f}초) {title} {res}')
