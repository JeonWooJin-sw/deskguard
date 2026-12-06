package com.woojin.deskguard;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;

public class EventPageTest {

    @Test
    public void readsCountNextAndResults() throws Exception {
        JSONObject json = new JSONObject().put("count", 45)
                .put("next", "http://10.0.2.2:8000/api_root/events/?page=2")
                .put("previous", JSONObject.NULL)
                .put("results", new JSONArray()
                        .put(Json.event(2, "appear", "cup", 1, "2026-12-06T13:05:12+09:00"))
                        .put(Json.event(1, "appear", "book", 1, "2026-12-06T13:04:50+09:00")));
        EventPage page = EventPage.fromJson(json);
        assertEquals(45, page.count);
        assertEquals("http://10.0.2.2:8000/api_root/events/?page=2", page.next);
        assertEquals(2, page.results.size());
    }

    @Test
    public void lastPageHasNoNext() throws Exception {
        JSONObject json = new JSONObject().put("count", 0).put("next", JSONObject.NULL).put("results", new JSONArray());
        assertNull(EventPage.fromJson(json).next);
    }
}
