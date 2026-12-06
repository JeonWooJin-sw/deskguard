package com.woojin.deskguard;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 물건 탭 : 오늘 기록을 물건 종류(label)별로 묶은 것 */
public class LabelSummary {

    public final String label;
    public int appear;
    public int gone;
    public int alerts;
    public EventItem latest;        // 이 종류의 가장 최근 기록 (사진·시각 표시)

    LabelSummary(String label) {
        this.label = label;
    }

    /** events 는 서버가 준 최신순 목록 -> 처음 만난 기록이 그 종류의 가장 최근 기록 */
    public static List<LabelSummary> group(List<EventItem> events) {
        Map<String, LabelSummary> map = new LinkedHashMap<>();
        for (EventItem event : events) {
            LabelSummary summary = map.get(event.label);
            if (summary == null) {
                summary = new LabelSummary(event.label);
                summary.latest = event;
                map.put(event.label, summary);
            }
            if (event.isGone()) summary.gone++;
            else summary.appear++;
            if (event.isAlert) summary.alerts++;
        }
        return new ArrayList<>(map.values());
    }
}
