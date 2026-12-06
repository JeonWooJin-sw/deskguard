"""DeskGuard 엣지 모듈

tracker.py  물건 추적 (같은 종류도 번호로 구분, 나타남/사라짐 판단)
drawing.py  이벤트 사진, 사람 흐림, 실행 화면 표시
client.py   서버 REST API (토큰, heartbeat, 이벤트 게시)
uplink.py   통신 스레드 (설정 받기, 실패 시 다시 보내기)
"""
