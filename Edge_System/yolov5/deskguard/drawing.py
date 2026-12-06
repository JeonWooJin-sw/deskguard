"""이벤트 사진 만들기, 사람 흐리게 하기(F3), 실행 화면에 물건 번호 표시"""
import cv2

ORANGE = (36, 138, 239)     # BGR (#ef8a24)
GREEN = (50, 125, 46)
RED = (40, 40, 198)
GRAY = (160, 160, 160)
WHITE = (255, 255, 255)


def resize_width(image, width):
    """가로 width 로 줄인 사진과 줄인 비율 (이미 작으면 그대로)"""
    h, w = image.shape[:2]
    if w <= width:
        return image.copy(), 1.0
    scale = width / w
    return cv2.resize(image, (width, round(h * scale)), interpolation=cv2.INTER_AREA), scale


def scale_box(box, scale):
    return tuple(int(round(v * scale)) for v in box)


def blur_people(image, boxes):
    """사람 상자 안을 흐리게 (재실 모드 F3). 원본은 그대로 두고 새 사진을 돌려줌"""
    out = image.copy()
    h, w = out.shape[:2]
    for box in boxes:
        x1, y1, x2, y2 = box
        x1, y1 = max(0, int(x1)), max(0, int(y1))
        x2, y2 = min(w, int(x2)), min(h, int(y2))
        if x2 - x1 < 2 or y2 - y1 < 2:
            continue
        region = out[y1:y2, x1:x2]
        k = max(3, (min(x2 - x1, y2 - y1) // 4) | 1)       # 상자 크기에 맞춘 홀수 커널
        out[y1:y2, x1:x2] = cv2.GaussianBlur(region, (k, k), 0)
    return out


def label_box(image, box, text, color, thickness=3):
    """상자와 이름표 (OpenCV 글꼴이라 영어로 씀: cell phone #2)"""
    x1, y1, x2, y2 = [int(v) for v in box]
    cv2.rectangle(image, (x1, y1), (x2, y2), color, thickness)
    (tw, th), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
    top = max(0, y1 - th - base - 6)
    cv2.rectangle(image, (x1, top), (x1 + tw + 8, top + th + base + 6), color, -1)
    cv2.putText(image, text, (x1 + 4, top + th + 3), cv2.FONT_HERSHEY_SIMPLEX, 0.6, WHITE, 2, cv2.LINE_AA)
    return image


def event_picture(image, box, text, color, footer=None):
    """이벤트 사진 : 해당 물건만 굵게 표시 + 아래에 시각 등 한 줄"""
    out = label_box(image.copy(), box, text, color)
    if footer:
        h = out.shape[0]
        cv2.rectangle(out, (0, h - 28), (out.shape[1], h), (0, 0, 0), -1)
        cv2.putText(out, footer, (8, h - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.55, WHITE, 1, cv2.LINE_AA)
    return out


def draw_tracks(image, tracks, now, disappear_seconds):
    """detect.py 실행 창에 물건 번호와 상태를 겹쳐 그림 (있음: 초록, 안 보이는 중: 주황 + 남은 시간)"""
    for track in tracks:
        if not track.present:
            continue
        if track.misses == 0:
            label_box(image, track.box, track.name, GREEN, 2)
        else:
            left = max(0.0, disappear_seconds - (now - track.last_time))
            label_box(image, track.box, f'{track.name} ? {left:.1f}s', ORANGE, 2)
    return image
