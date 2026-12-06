# DeskGuard 앱 (Client_System)

책상 위 물건 지킴이의 안드로이드 앱. 공통평가 02 의 PhotoViewer(Java) 프로젝트에서 시작해서
패키지를 `com.woojin.deskguard` 로 바꾸고 화면을 새로 만들었다. (`BackgroundTask.java` 만 그대로 가져옴)

- Android Studio, compileSdk 37 / minSdk 24, Java 11
- 테스트 에뮬레이터 : Medium Phone API 37 (Android 17)

## 실행

1. 서버 실행 (로컬이면 `python manage.py runserver 0.0.0.0:8000`)
2. Android Studio 에서 `Client_System` 폴더 열기 → Gradle Sync → Run
3. 로그인 화면에서 서버 고르기 : `PythonAnywhere` 또는 `내 컴퓨터 (에뮬레이터)` (= `http://10.0.2.2:8000`)
4. 처음 실행하면 로컬 네트워크 권한(Android 17, 로컬 서버일 때)과 알림 권한을 물어봄

명령줄 빌드·테스트 : `./gradlew assembleDebug testDebugUnitTest`

## 화면

| 화면 | 하는 일 | 서버 API |
|---|---|---|
| 로그인 | 토큰 받기, 볼 수 있는 책상 카메라 고르기 (비밀번호는 저장하지 않음) | `POST /api-token-auth/`, `GET /api_root/devices/` |
| 홈 | 외출 모드 스위치(F1), 새 경보 띠, 책상 위 물건 현황 (5초마다 새로고침) | `GET·PATCH /api_root/devices/{id}/`, `GET /api_root/devices/{id}/status/` |
| 타임라인 | 감지 사진 목록, 오늘 / 물건 / 사라짐만 / 경보만, 20개씩 이어 받기 | `GET /api_root/events/?device=&date=&label=&kind=&alert=` |
| 물건 | 오늘 감지한 물건 종류별 횟수 | `GET /api_root/events/?date=&size=100` |
| 물건별 기록 | 마지막으로 본 모습, 오늘 나타남·사라짐·경보 수, 기록 목록 | `GET /api_root/events/?label=&track=` |
| 경보 상세 | 사진, 마지막으로 본 시각, 사라짐 확정 시각, 위치, '확인했어요'(F1) | `GET·PATCH /api_root/events/{id}/`, `GET /api_root/events/{id}/image/` |
| 설정 | 감시할 물건(COCO 80종), 재실 모드 사람 흐림 (F2·F3), 로그아웃 | `PATCH /api_root/devices/{id}/` |

외출 모드인 동안 `AlertService`(포그라운드 서비스)가 10초마다 `GET /api_root/events/?alert=1&after=마지막 번호`
로 새 경보를 확인해서 사진이 들어간 알림을 띄운다. 사진 주소도 토큰이 있어야 열린다(F3).

## 구조

```
app/src/main/java/com/woojin/deskguard/
├── LoginActivity.java     로그인
├── MainActivity.java      아래 탭 4개, 권한 요청, 로그아웃
├── HomeFragment.java      홈 (외출 모드, 경보 띠, 물건 현황)  + ObjectAdapter
├── TimelineFragment.java  타임라인 (칩 필터, 20개씩)          + TimelineAdapter, DayRows
├── ItemsFragment.java     물건 탭                             + LabelAdapter, LabelSummary
├── ItemActivity.java      물건별 기록
├── AlertActivity.java     경보·감지 상세, 확인 처리
├── SettingsFragment.java  감시 설정 (F2)
├── AlertService.java      외출 모드 새 경보 확인 (F1)          + Notifications
├── DeskGuardApi.java      REST API (HttpURLConnection + org.json, 토큰 헤더)
├── Device, DeviceStatus, EventItem, EventPage   서버 JSON -> 객체
├── ImageLoader.java       사진 비동기 로딩 + 메모리 캐시 (토큰 필요한 주소라 직접 받음)
├── Prefs.java             서버 주소·토큰·선택한 기기 저장
├── Labels, TimeText, Net, Errors, Screens, Tasks, BackgroundTask   도우미
app/src/test/java/com/woojin/deskguard/   JVM 단위 테스트 (JSON 해석, 시각 계산, 주소 판단, 목록 묶기)
```
