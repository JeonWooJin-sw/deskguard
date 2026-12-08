# DeskGuard 엣지 (Edge_System)

`yolov5/` 는 ultralytics/yolov5 (커밋 `cb2f17f`) 를 그대로 가져온 것이고,
강의자료 ch08 처럼 `detect.py` 가 프레임마다 `changedetection.py` 의 `add()` 를 부르게 해서 붙였다.

## 새로 만든 파일

| 파일 | 하는 일 |
|---|---|
| `yolov5/changedetection.py` | `ChangeDetection` : 감시할 물건만 골라 추적기에 넣고, 나타남·사라짐이 생기면 사진을 만들어 서버로 보냄. 서버 설정(모드·감시 물건·사람 흐림)을 5초 안에 반영 (F2) |
| `yolov5/deskguard/tracker.py` | `ObjectTracker` : IoU 로 이전 프레임 물건과 이어 붙여 같은 물건은 같은 번호 (cup #1, cup #2). 시간 기준으로 나타남(0.4초)·사라짐(2초) 판단, 손(사람 상자)에 가려진 동안은 사라짐 시간을 세지 않음 |
| `yolov5/deskguard/uplink.py` | `Uplink` : 통신 스레드. 이벤트 큐 전송, 실패하면 다시 보냄, 5초마다 heartbeat |
| `yolov5/deskguard/client.py` | `DeskGuardClient` : 서버 REST API (토큰 로그인, heartbeat, 이벤트 multipart 게시, 401 이면 다시 로그인) |
| `yolov5/deskguard/drawing.py` | 이벤트 사진 (물건 상자 + 아래 시각), 재실 모드 사람 흐리게 (F3), 실행 창에 물건 번호 표시 |
| `yolov5/ch08_changedetection.py` | 비교용 강의 코드 방식 (`DESKGUARD_COMPARE=ch08`) |
| `yolov5/deskguard/tests/` | 단위 테스트 72개 (웹캠·서버 없이 검출 결과를 직접 넣어 확인) |

## detect.py 에서 바꾼 곳 (`# added by woojin`, `# changed by woojin` 으로 표시)

| 줄 | 내용 |
|---|---|
| 68 | `from changedetection import create_change_detection` |
| 202 | `cd = create_change_detection(names)` |
| 248 | 상자를 그리기 전 원본 프레임 복사 (이벤트 사진용) |
| 281 | 미리보기 창에는 신뢰도 0.25 이상 상자만 그림 |
| 290~293 | 영상 시각(웹캠은 실제 시각)과 함께 `cd.add()`, 실행 창에 물건 번호·상태 표시 |
| 324 | 끝날 때 남은 이벤트 전송 `cd.close()` |
| 386 | `--conf-thres` 기본값 0.25 → 0.1 (0.1~0.25 상자는 이미 있는 물건을 이어 가는 데만 씀) |

## 실행

```bash
cd yolov5
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
export DESKGUARD_HOST=https://woojin123123.pythonanywhere.com DESKGUARD_USER=woojin0399 DESKGUARD_PASSWORD=...
export DESKGUARD_DEVICE=desk-0399 DESKGUARD_TAG=0399
python detect.py --source 0 --device mps          # 웹캠
python detect.py --source desk.mp4 --device mps   # 직접 찍은 영상
```

터미널 출력 예

```
[18:31:20] 로그인 : woojin0399 @ https://woojin123123.pythonanywhere.com (토큰 a9a8e0...)
[18:31:20] 판단 기준 - 나타남 0.4초 / 사라짐 2.0초 / 새 물건 신뢰도 0.25 이상, 있던 물건 유지 0.1 이상
[18:31:21] 설정 반영 - 감시 모드 외출 (사라지면 경보) / 감시할 물건 10종 : ...
[18:31:25] 나타남 cup #1 -> 서버로 보냄
[18:31:25] 서버 저장 #12 cup #1 나타남 (0399)
[18:32:10] 사라짐 cup #2 (마지막 18:32:08) -> 서버로 보냄
[18:32:10] 서버 저장 #15 cup #2 사라짐 (0399) ★경보
```

## 테스트

```bash
cd yolov5
python -m unittest discover -s deskguard/tests -t .
coverage run --branch --source=deskguard,changedetection,ch08_changedetection --omit="deskguard/tests/*" -m unittest discover -s deskguard/tests -t .
coverage report      # 100%
```
