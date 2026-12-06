package com.woojin.deskguard;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.json.JSONObject;
import org.junit.Test;

public class EventItemTest {

    @Test
    public void fromJson_readsServerFields() throws Exception {
        JSONObject json = Json.event(7, "disappear", "cell phone", 2, "2026-12-06T14:32:05.120000+09:00")
                .put("seen_at", "2026-12-06T14:31:58+09:00")
                .put("mode", "away")
                .put("position", "왼쪽 아래")
                .put("is_alert", true);
        EventItem e = EventItem.fromJson(json);
        assertEquals(7, e.id);
        assertEquals("desk-0399", e.deviceName);
        assertTrue(e.isGone());
        assertTrue(e.isAlert);
        assertFalse(e.checked);
        assertEquals("", e.checkedAt);                      // null -> 빈 문자열
        assertEquals("2026-12-06T14:31:58+09:00", e.seenAt);
        assertEquals("외출", e.modeKo());
        assertEquals("cell phone #2 (0399)", e.title);
        assertEquals("왼쪽 아래", e.position);
        assertEquals("", Json.item(8, "appear", "cup", 1, "2026-12-06T13:05:12+09:00").position);  // 위치 없는 예전 기록
    }

    @Test
    public void koreanTexts() throws Exception {
        EventItem phone = Json.item(1, "disappear", "cell phone", 2, "2026-12-06T14:32:05+09:00");
        assertEquals("휴대폰 #2", phone.nameKo());
        assertEquals("휴대폰 #2 사라짐", phone.shortTitle());
        assertEquals("휴대폰이 사라졌습니다", phone.shortMessage());
        assertEquals("휴대폰이 책상에서 사라졌습니다", phone.alertMessage());

        EventItem cup = Json.item(2, "appear", "cup", 1, "2026-12-06T13:05:12+09:00");
        assertEquals("컵 #1 나타남", cup.shortTitle());
        assertEquals("컵이 나타났습니다", cup.shortMessage());
        assertEquals("재실", cup.modeKo());
    }

    @Test
    public void personIsShownAsIntruder() throws Exception {
        EventItem person = Json.item(3, "appear", "person", 1, "2026-12-06T14:40:00+09:00");
        assertTrue(person.isPerson());
        assertEquals("사람 등장", person.shortTitle());
        assertEquals("사람이 나타났습니다", person.shortMessage());
        assertEquals("외출 중에 책상에 사람이 나타났습니다", person.alertMessage());
    }

    @Test
    public void josa_followsLastSyllable() {
        assertEquals("이", EventItem.josa("휴대폰"));     // 받침 있음
        assertEquals("가", EventItem.josa("마우스"));     // 받침 없음
        assertEquals("이", EventItem.josa("laptop"));    // 한글이 아니면 "이"
        assertEquals("이", EventItem.josa(""));
    }

    @Test
    public void historyText() throws Exception {
        JSONObject json = Json.event(4, "disappear", "cell phone", 2, "2026-12-06T14:32:05+09:00")
                .put("mode", "away").put("is_alert", true);
        EventItem alert = EventItem.fromJson(json);
        assertEquals("사라짐 (외출 · 경보)", alert.historyText(false));
        assertEquals("사라짐 #2 (외출 · 경보)", alert.historyText(true));
        EventItem log = Json.item(5, "disappear", "book", 1, "2026-12-06T11:20:08+09:00");
        assertEquals("사라짐 (재실 · 기록)", log.historyText(false));
        assertEquals("나타남", Json.item(6, "appear", "book", 1, "2026-12-06T09:41:00+09:00").historyText(false));
    }
}
