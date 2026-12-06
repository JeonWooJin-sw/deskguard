# DeskGuard 서버 (Service_System)

공통평가 02 의 PhotoBlogServer(Django 6.1.1 / DRF 3.18.1)에 `guard` 앱을 더해서 만들었다.
02 블로그(`blog` 앱)는 `/blog/` 아래로 옮기고, 블로그도 로그인한 사람만 볼 수 있게 바꿨다.

- 배포 주소 : https://woojin123123.pythonanywhere.com
- Python 3.13

## 실행

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py deskguard_accounts --owner woojin0399 --viewer viewer0399 --device desk-0399
python manage.py runserver 0.0.0.0:8000
```

`deskguard_accounts` : 주인 계정, 조회용 계정, 책상 카메라를 만들고 조회용 계정에 공유한다.
비밀번호는 화면에서 입력하거나 `DESKGUARD_OWNER_PASSWORD`, `DESKGUARD_VIEWER_PASSWORD` 환경변수로 넣는다.

## API (토큰 발급 외에는 모두 토큰 필요)

헤더 : `Authorization: Token <토큰>` (강의 코드처럼 `JWT <토큰>` 도 됨)

| 메서드 | 주소 | 설명 | 누가 |
|---|---|---|---|
| POST | `/api-token-auth/` | username, password → token | 누구나 |
| POST | `/api_root/devices/heartbeat/` | 엣지 살아 있음 알림 {name, session, fps} → 응답으로 설정 (처음이면 기기 등록) | 주인 |
| GET | `/api_root/devices/` | 볼 수 있는 책상 카메라 (본인 것 + 공유받은 것) | 주인·조회용 |
| GET / PATCH | `/api_root/devices/{id}/` | 설정 : mode(home/away), watch_labels(COCO 이름 목록), blur_person | 보기 : 둘 다, 바꾸기 : 주인 |
| GET | `/api_root/devices/{id}/status/` | 책상 위 물건 현황 (지금 실행에서 물건마다 마지막 상태), 확인 안 한 경보 수 | 주인·조회용 |
| POST | `/api_root/events/` | 엣지가 이벤트 게시 (multipart : device, kind, label, track_id, title, created, seen_at, session, confidence, box, image) | 주인 |
| GET | `/api_root/events/` | 이벤트 목록 (최신순, 20개씩 `?page=`, `?size=` 최대 100) | 주인·조회용 |
| GET | `/api_root/events/{id}/` | 이벤트 하나 | 주인·조회용 |
| PATCH | `/api_root/events/{id}/` | 경보 확인 {"checked": true} (다른 값은 무시) | 주인 |
| DELETE | `/api_root/events/{id}/` | 삭제 (사진 파일도 같이) | 주인 |
| GET | `/api_root/events/{id}/image/`, `/thumbnail/` | 사진, 목록용 작은 사진 (권한 확인 후 내려줌) | 주인·조회용 |

목록 조건 : `device`, `date=YYYY-MM-DD`, `label=cell phone`, `kind=appear|disappear`, `alert=1`, `checked=0`,
`track=2`, `after=이벤트 번호` (앱이 새 경보만 받을 때). 잘못된 값은 400.

이벤트를 받을 때 서버가 하는 일
- `is_alert` : 기기가 외출 모드이고 (사라짐이거나 사람이 나타남) 이면 경보 (F1)
- `mode` : 그때의 감시 모드를 같이 저장
- `box` 가 있으면 그 주변만 4:3 으로 잘라 썸네일을 만들고, 사진 9칸 중 위치(`position`, 예 : 왼쪽 아래)를 저장

## 웹 화면 (로그인 필요)

| 주소 | 화면 |
|---|---|
| `/` | 책상 현황 (모드 바꾸기, 새 경보, 물건 목록), 최근 사진 |
| `/events/` | 감지 기록 (날짜·물건·종류·경보로 거르기, 20개씩) |
| `/events/{id}/` | 감지 상세 (확인 처리, 삭제는 주인만) |
| `/accounts/login/` | 로그인 |
| `/blog/` | 공통평가 02 블로그 (로그인 필요하게 바꿈) |
| `/admin/` | 관리자 |

## 사진 보호 (F3)

- 감지 사진은 `MEDIA_ROOT` 밖의 `private_media/` 에 저장 → `/media/` 주소로는 열리지 않는다
- 사진은 `/api_root/events/{id}/image/` 처럼 권한을 확인하는 view 로만 내려준다 (주인, 공유받은 조회용 계정만)
- 모든 API 기본 권한 `IsAuthenticated`, 남의 기기에는 게시·수정·삭제 불가

## 테스트

```bash
python manage.py test               # 140개
coverage run manage.py test && coverage report     # 100%
```

## PythonAnywhere

- 웹앱 : Manual configuration, Python 3.13, source `/home/woojin123123/deskguard/Service_System`
- WSGI 파일에 `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=0` 을 `os.environ` 으로 넣음 (저장소에는 없음)
- Static files : `/static/` → `/home/woojin123123/deskguard/Service_System/staticfiles` (`collectstatic`)
- `/media/` 는 매핑하지 않음 (블로그 사진도 로그인 확인 view 로 내려줌)
