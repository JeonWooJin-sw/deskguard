# DeskGuard - 책상 위 물건 지킴이

모바일/웹서비스 프로젝트 기말 프로젝트 · 2023110399 전우진

책상을 위에서 비추는 카메라(YOLOv5)가 물건마다 번호를 붙여 추적하고, 물건이 **나타나거나 사라지면**
사진과 함께 서버(Django)에 올린다. 외출 모드에서 물건이 사라지면 앱(Android)에 사진이 들어간 경보 알림이 온다.

- 서비스 : https://woojin123123.pythonanywhere.com
- 저장소 : https://github.com/JeonWooJin-sw/deskguard

```
Edge(YOLOv5, 맥북) --HTTPS 443, 토큰--> Service(Django, PythonAnywhere) <--HTTPS 443, 토큰-- Client(Android 앱)
   나타남·사라짐 + 사진 POST                이벤트·설정 저장, 사진 보호                  현황·타임라인·경보 알림·설정
   5초마다 heartbeat 로 설정 받아 감 <------------------------------------------------- 설정 PATCH
```

## 폴더

| 폴더 | 내용 |
|---|---|
| `Edge_System/yolov5` | YOLOv5 (ultralytics `cb2f17f`) + DeskGuard 변경 감지 (`changedetection.py`, `deskguard/`) |
| `Service_System` | Django 서버 (`guard` = DeskGuard, `blog` = 공통평가 02 블로그) |
| `Client_System` | 안드로이드 앱 (Java) |
| `FinalTerm 보고서.pptx` | 결과 보고서 |
| `url.txt` | 서비스 주소, 저장소 주소, 채점용 조회 계정 (보기만 가능, 수정·삭제 권한 없음) |

## 실행

### 1. 서버 (Service_System)

```bash
cd Service_System
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
# 주인 계정, 조회용 계정, 책상 카메라 준비 (비밀번호는 화면에서 입력하거나 환경변수로)
python manage.py deskguard_accounts --owner woojin0399 --viewer viewer0399 --device desk-0399
python manage.py runserver 0.0.0.0:8000       # 에뮬레이터에서는 http://10.0.2.2:8000
```

### 2. 엣지 (Edge_System/yolov5)

```bash
cd Edge_System/yolov5
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
export DESKGUARD_HOST=https://woojin123123.pythonanywhere.com   # 로컬이면 http://127.0.0.1:8000
export DESKGUARD_USER=woojin0399 DESKGUARD_PASSWORD=...          # 값은 직접 입력
export DESKGUARD_DEVICE=desk-0399 DESKGUARD_TAG=0399
python detect.py --source 0 --device mps              # 웹캠 (맥 M 칩은 mps, 없으면 빼기)
python detect.py --source desk.mp4 --device mps       # 직접 찍은 영상 (실제 속도로 처리)
DESKGUARD_COMPARE=ch08 python detect.py --source desk.mp4   # 강의 코드 방식으로 비교 (적용 전 측정)
```

### 3. 앱 (Client_System)

Android Studio 에서 `Client_System` 열기 → Run. 로그인 화면에서 서버(PythonAnywhere / 내 컴퓨터)를 고른다.
명령줄 : `./gradlew assembleDebug testDebugUnitTest`

## 환경변수 (값은 저장소에 없음)

| 이름 | 쓰는 곳 | 설명 |
|---|---|---|
| `DJANGO_SECRET_KEY` | 서버 | Django 비밀 키. 없으면 실행할 때마다 임시 키 (로컬 개발용) |
| `DJANGO_DEBUG` | 서버 | `0` 이면 DEBUG 끔 (PythonAnywhere), 기본 `1` |
| `DESKGUARD_OWNER_PASSWORD`, `DESKGUARD_VIEWER_PASSWORD` | 서버 `deskguard_accounts` | 새 계정 비밀번호 (없으면 화면에서 입력) |
| `DESKGUARD_HOST` | 엣지 | 서버 주소 (기본 `http://127.0.0.1:8000`) |
| `DESKGUARD_USER`, `DESKGUARD_PASSWORD` | 엣지 | 서버 계정 |
| `DESKGUARD_DEVICE` | 엣지 | 책상 카메라 이름 (처음 heartbeat 때 서버에 자동 등록) |
| `DESKGUARD_TAG` | 엣지 | 게시 제목 끝에 붙일 문자열 (학번 뒤 4자리 `0399`) |
| `DESKGUARD_APPEAR_SECONDS`, `DESKGUARD_DISAPPEAR_SECONDS` | 엣지 | 나타남·사라짐 판단 시간 (기본 0.4초, 2초) |
| `DESKGUARD_NEW_CONF`, `DESKGUARD_KEEP_CONF` | 엣지 | 새 물건 최소 신뢰도(0.25), 있던 물건 유지 최소 신뢰도(0.1) |
| `DESKGUARD_IOU` | 엣지 | 같은 물건으로 이어 붙일 IoU 기준 (기본 0.3) |
| `DESKGUARD_REALTIME` | 엣지 | `1` 이면 영상 파일을 실제 속도로 처리 (기본 `1`) |
| `DESKGUARD_COMPARE` | 엣지 | `ch08` 이면 강의 코드 방식으로 실행 (비교 측정용) |

로컬에서는 저장소 밖에 둔 `.env` 파일(`.gitignore` 에 등록)에 적어 두고 `set -a; source .env; set +a` 로 읽었다.

## 테스트

```bash
cd Service_System && python manage.py test                       # 서버 140개
cd Edge_System/yolov5 && python -m unittest discover -s deskguard/tests -t .   # 엣지 72개
cd Client_System && ./gradlew testDebugUnitTest                  # 앱 31개
```

커버리지(서버·엣지 100%) : `coverage run manage.py test && coverage report`,
`coverage run --branch --source=deskguard,changedetection,ch08_changedetection --omit="deskguard/tests/*" -m unittest discover -s deskguard/tests -t .`

## 자유 기능

| | 기능 | 해결하는 문제 |
|---|---|---|
| F1 | 사라짐 경보 (외출 모드) | 강의 코드는 새로 나타난 것만 게시해서 물건이 없어진 것은 알 수 없었음 |
| F2 | 감시 설정 원격 반영 | 감시할 물체·모드를 바꾸려면 `--classes` 를 바꿔 엣지를 다시 켜야 했음 |
| F3 | 사진 보호 | 02 서버는 로그인 없이 `/api_root/Post/` 와 `/media/` 로 누구나 사진을 볼 수 있었음 |
