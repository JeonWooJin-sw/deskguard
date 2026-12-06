package com.woojin.deskguard;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/** 이벤트 목록 한 페이지 (서버가 20개씩 나눠 줌, next = 다음 페이지 주소) */
public class EventPage {

    public final int count;
    public final String next;
    public final List<EventItem> results;

    public EventPage(int count, String next, List<EventItem> results) {
        this.count = count;
        this.next = next;
        this.results = results;
    }

    public static EventPage fromJson(JSONObject json) throws JSONException {
        List<EventItem> results = new ArrayList<>();
        JSONArray array = json.getJSONArray("results");
        for (int i = 0; i < array.length(); i++) results.add(EventItem.fromJson(array.getJSONObject(i)));
        String next = json.isNull("next") ? null : json.optString("next", null);
        return new EventPage(json.optInt("count", results.size()), next, results);
    }
}
