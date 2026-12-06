"""YOLOv5(MS COCO) 80종 물체 이름과 한글 이름

엣지(YOLOv5)가 보내는 label 은 영어 이름 그대로이고, 화면에는 한글 이름을 같이 보여준다.
"""

COCO_LABELS = [
    'person', 'bicycle', 'car', 'motorcycle', 'airplane', 'bus', 'train', 'truck', 'boat',
    'traffic light', 'fire hydrant', 'stop sign', 'parking meter', 'bench', 'bird', 'cat', 'dog',
    'horse', 'sheep', 'cow', 'elephant', 'bear', 'zebra', 'giraffe', 'backpack', 'umbrella',
    'handbag', 'tie', 'suitcase', 'frisbee', 'skis', 'snowboard', 'sports ball', 'kite',
    'baseball bat', 'baseball glove', 'skateboard', 'surfboard', 'tennis racket', 'bottle',
    'wine glass', 'cup', 'fork', 'knife', 'spoon', 'bowl', 'banana', 'apple', 'sandwich', 'orange',
    'broccoli', 'carrot', 'hot dog', 'pizza', 'donut', 'cake', 'chair', 'couch', 'potted plant',
    'bed', 'dining table', 'toilet', 'tv', 'laptop', 'mouse', 'remote', 'keyboard', 'cell phone',
    'microwave', 'oven', 'toaster', 'sink', 'refrigerator', 'book', 'clock', 'vase', 'scissors',
    'teddy bear', 'hair drier', 'toothbrush',
]

KOREAN = [
    '사람', '자전거', '자동차', '오토바이', '비행기', '버스', '기차', '트럭', '보트',
    '신호등', '소화전', '정지 표지판', '주차 미터기', '벤치', '새', '고양이', '개',
    '말', '양', '소', '코끼리', '곰', '얼룩말', '기린', '백팩', '우산',
    '핸드백', '넥타이', '여행 가방', '원반', '스키', '스노보드', '공', '연',
    '야구 배트', '야구 글러브', '스케이트보드', '서프보드', '테니스 라켓', '병',
    '와인잔', '컵', '포크', '나이프', '숟가락', '그릇', '바나나', '사과', '샌드위치', '오렌지',
    '브로콜리', '당근', '핫도그', '피자', '도넛', '케이크', '의자', '소파', '화분',
    '침대', '식탁', '변기', 'TV', '노트북', '마우스', '리모컨', '키보드', '휴대폰',
    '전자레인지', '오븐', '토스터', '싱크대', '냉장고', '책', '시계', '꽃병', '가위',
    '곰 인형', '헤어드라이어', '칫솔',
]

LABEL_KO = dict(zip(COCO_LABELS, KOREAN))

# 처음 등록되는 책상 카메라가 지켜볼 물건 (앱 설정에서 바꿀 수 있음)
DEFAULT_WATCH_LABELS = [
    'cell phone', 'laptop', 'book', 'cup', 'bottle', 'mouse', 'keyboard', 'backpack', 'handbag', 'remote',
]


def label_ko(label):
    """'cell phone' -> '휴대폰' (모르는 이름은 그대로)"""
    return LABEL_KO.get(label, label)
