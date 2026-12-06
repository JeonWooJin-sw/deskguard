package com.woojin.deskguard;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/** YOLOv5(MS COCO) 80종 물체 이름과 한글 이름 (서버 guard/labels.py 와 같은 순서) */
public final class Labels {

    public static final String[] COCO = {
            "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck",
            "boat", "traffic light", "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat",
            "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe",
            "backpack", "umbrella", "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard",
            "sports ball", "kite", "baseball bat", "baseball glove", "skateboard", "surfboard", "tennis racket", "bottle",
            "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
            "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake",
            "chair", "couch", "potted plant", "bed", "dining table", "toilet", "tv", "laptop",
            "mouse", "remote", "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
            "refrigerator", "book", "clock", "vase", "scissors", "teddy bear", "hair drier", "toothbrush"
    };

    public static final String[] KOREAN = {
            "사람", "자전거", "자동차", "오토바이", "비행기", "버스", "기차", "트럭",
            "보트", "신호등", "소화전", "정지 표지판", "주차 미터기", "벤치", "새", "고양이",
            "개", "말", "양", "소", "코끼리", "곰", "얼룩말", "기린",
            "백팩", "우산", "핸드백", "넥타이", "여행 가방", "원반", "스키", "스노보드",
            "공", "연", "야구 배트", "야구 글러브", "스케이트보드", "서프보드", "테니스 라켓", "병",
            "와인잔", "컵", "포크", "나이프", "숟가락", "그릇", "바나나", "사과",
            "샌드위치", "오렌지", "브로콜리", "당근", "핫도그", "피자", "도넛", "케이크",
            "의자", "소파", "화분", "침대", "식탁", "변기", "TV", "노트북",
            "마우스", "리모컨", "키보드", "휴대폰", "전자레인지", "오븐", "토스터", "싱크대",
            "냉장고", "책", "시계", "꽃병", "가위", "곰 인형", "헤어드라이어", "칫솔"
    };

    /** 설정 화면에서 위에 먼저 보여줄 책상 위 물건 */
    public static final List<String> DESK_ITEMS = Arrays.asList(
            "cell phone", "laptop", "book", "cup", "bottle", "mouse", "keyboard", "backpack", "handbag",
            "remote", "umbrella", "scissors", "wine glass", "clock", "teddy bear", "vase", "tv", "suitcase");

    private static final Map<String, String> KO = new HashMap<>();

    static {
        for (int i = 0; i < COCO.length; i++) KO.put(COCO[i], KOREAN[i]);
    }

    private Labels() {
    }

    /** "cell phone" -> "휴대폰" (모르는 이름은 그대로) */
    public static String ko(String label) {
        String name = KO.get(label);
        return name == null ? label : name;
    }

    /** "휴대폰 #2" */
    public static String name(String label, int track) {
        return ko(label) + " #" + track;
    }

    /** 설정 화면에 보일 물건 : 접었을 때는 자주 쓰는 책상 물건 10종 + 지금 감시 중인 것, 펼치면 79종 */
    public static List<String> settingsVisible(List<String> watching, boolean expanded) {
        List<String> order = settingsOrder();
        if (expanded) return order;
        List<String> common = DESK_ITEMS.subList(0, 10);
        List<String> result = new ArrayList<>();
        for (String label : order) {
            if (common.contains(label) || watching.contains(label)) result.add(label);
        }
        return result;
    }

    /** 설정 화면 순서 : 책상 물건 먼저, 나머지는 COCO 순서 (사람은 물건이 아니라서 뺌) */
    public static List<String> settingsOrder() {
        List<String> order = new ArrayList<>(DESK_ITEMS);
        for (String label : COCO) {
            if (!order.contains(label) && !label.equals("person")) order.add(label);
        }
        return order;
    }
}
