package com.woojin.deskguard;

import static org.junit.Assert.assertEquals;

import org.junit.Test;

public class TimeTextTest {

    private static final String T = "2026-12-06T21:03:15.123456+09:00";

    @Test
    public void parts() {
        assertEquals("21:03:15", TimeText.time(T));
        assertEquals("21:03", TimeText.hm(T));
        assertEquals("2026-12-06", TimeText.day(T));
        assertEquals("12월 6일 (일)", TimeText.dayHeader(T));       // 2026-12-06 은 일요일
        assertEquals("", TimeText.time(""));
        assertEquals("", TimeText.time(null));
    }

    @Test
    public void millis_withOffsetAndFraction() {
        // 21:03:15.123 KST = 12:03:15.123 UTC
        assertEquals(1796558595123L, TimeText.millis(T));
        assertEquals(1796558595000L, TimeText.millis("2026-12-06T12:03:15Z"));
        assertEquals(1796558595000L, TimeText.millis("2026-12-06T21:03:15+09:00"));
        assertEquals(-1, TimeText.millis("어제"));
    }

    @Test
    public void secondsBetween() {
        assertEquals(2.1, TimeText.secondsBetween("2026-12-06T14:31:58.000+09:00",
                "2026-12-06T14:32:00.100+09:00"), 1e-9);
        assertEquals(-1, TimeText.secondsBetween("", "2026-12-06T14:32:00+09:00"), 1e-9);
    }

    @Test
    public void ago() {
        long now = TimeText.millis("2026-12-06T21:03:20+09:00");
        assertEquals("방금", TimeText.ago("2026-12-06T21:03:19+09:00", now));
        assertEquals("5초 전", TimeText.ago("2026-12-06T21:03:15+09:00", now));
        assertEquals("2분 전", TimeText.ago("2026-12-06T21:01:00+09:00", now));
        assertEquals("3시간 전", TimeText.ago("2026-12-06T18:00:00+09:00", now));
        assertEquals("방금", TimeText.ago("2026-12-06T21:03:30+09:00", now));    // 시계가 조금 달라도 음수 안 나오게
    }

    @Test
    public void today_isServerDate() {
        // UTC 로는 12월 5일 20시지만 한국은 12월 6일 05시
        assertEquals("2026-12-06", TimeText.today(TimeText.millis("2026-12-05T20:00:00Z")));
    }
}
