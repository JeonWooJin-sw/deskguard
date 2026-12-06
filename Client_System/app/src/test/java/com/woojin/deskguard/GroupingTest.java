package com.woojin.deskguard;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertSame;

import org.junit.Test;

import java.util.Arrays;
import java.util.List;

/** 타임라인 날짜 줄, 물건 탭 종류별 묶기 */
public class GroupingTest {

    @Test
    public void dayRows_insertHeaderWhenDayChanges() throws Exception {
        EventItem a = Json.item(3, "disappear", "cell phone", 2, "2026-12-07T09:00:00+09:00");
        EventItem b = Json.item(2, "appear", "cup", 1, "2026-12-06T13:05:12+09:00");
        EventItem c = Json.item(1, "appear", "book", 1, "2026-12-06T13:04:50+09:00");
        List<Object> rows = DayRows.build(Arrays.asList(a, b, c));
        assertEquals(Arrays.asList("12월 7일 (월)", a, "12월 6일 (일)", b, c), rows);
    }

    @Test
    public void labelSummary_countsPerLabel() throws Exception {
        EventItem phoneGone = EventItem.fromJson(Json.event(4, "disappear", "cell phone", 2,
                "2026-12-06T14:32:05+09:00").put("is_alert", true).put("mode", "away"));
        EventItem phoneAppear = Json.item(3, "appear", "cell phone", 2, "2026-12-06T13:02:31+09:00");
        EventItem cup = Json.item(2, "appear", "cup", 1, "2026-12-06T13:05:12+09:00");
        EventItem phoneOld = Json.item(1, "appear", "cell phone", 1, "2026-12-06T09:41:00+09:00");
        List<LabelSummary> groups = LabelSummary.group(Arrays.asList(phoneGone, cup, phoneAppear, phoneOld));
        assertEquals(2, groups.size());
        LabelSummary phone = groups.get(0);
        assertEquals("cell phone", phone.label);
        assertEquals(2, phone.appear);
        assertEquals(1, phone.gone);
        assertEquals(1, phone.alerts);
        assertSame(phoneGone, phone.latest);                // 최신순 목록의 첫 기록
        assertEquals("cup", groups.get(1).label);
    }
}
