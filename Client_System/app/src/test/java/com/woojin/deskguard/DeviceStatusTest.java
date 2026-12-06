package com.woojin.deskguard;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;

public class DeviceStatusTest {

    @Test
    public void fromJson() throws Exception {
        JSONObject gone = new JSONObject().put("label", "cell phone").put("track_id", 2).put("state", "gone")
                .put("since", "2026-12-06T14:32:05+09:00").put("seen_at", "2026-12-06T14:31:58+09:00")
                .put("event_id", 9).put("is_alert", true).put("thumbnail_url", "http://x/9/thumbnail/");
        JSONObject cup = new JSONObject().put("label", "cup").put("track_id", 1).put("state", "present")
                .put("since", "2026-12-06T13:05:12+09:00").put("seen_at", JSONObject.NULL)
                .put("event_id", 5).put("is_alert", false).put("thumbnail_url", "http://x/5/thumbnail/");
        JSONObject alert = Json.event(9, "disappear", "cell phone", 2, "2026-12-06T14:32:05+09:00");
        JSONObject json = new JSONObject().put("mode", "away").put("online", true)
                .put("last_seen", "2026-12-06T14:32:10+09:00").put("present_count", 1).put("gone_count", 1)
                .put("alert_count", 1).put("latest_alert", alert)
                .put("objects", new JSONArray().put(gone).put(cup));

        DeviceStatus s = DeviceStatus.fromJson(json);
        assertEquals(2, s.objects.size());
        assertFalse(s.objects.get(0).present);
        assertEquals("휴대폰 #2", s.objects.get(0).nameKo());
        assertTrue(s.objects.get(1).present);
        assertEquals("", s.objects.get(1).seenAt);
        assertEquals(1, s.alertCount);
        assertEquals(9, s.latestAlert.id);
    }

    @Test
    public void noAlert() throws Exception {
        JSONObject json = new JSONObject().put("mode", "home").put("online", false).put("last_seen", JSONObject.NULL)
                .put("present_count", 0).put("gone_count", 0).put("alert_count", 0)
                .put("latest_alert", JSONObject.NULL).put("objects", new JSONArray());
        DeviceStatus s = DeviceStatus.fromJson(json);
        assertNull(s.latestAlert);
        assertTrue(s.objects.isEmpty());
        assertEquals("", s.lastSeen);
    }
}
