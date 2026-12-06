package com.woojin.deskguard;

import java.util.ArrayList;
import java.util.List;

/** 타임라인 : 최신순 기록 사이사이에 날짜 줄 끼워 넣기 */
public final class DayRows {

    private DayRows() {
    }

    /** 날짜가 바뀌는 곳마다 "12월 6일 (일)" (String) 을 넣고, 기록은 EventItem 그대로 */
    public static List<Object> build(List<EventItem> events) {
        List<Object> rows = new ArrayList<>();
        String day = null;
        for (EventItem event : events) {
            String d = TimeText.day(event.created);
            if (!d.equals(day)) {
                rows.add(TimeText.dayHeader(event.created));
                day = d;
            }
            rows.add(event);
        }
        return rows;
    }
}
