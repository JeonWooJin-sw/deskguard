package com.woojin.deskguard;

import org.json.JSONException;
import org.json.JSONObject;

/** 테스트용 서버 응답 (서버 serializers.py 와 같은 필드) */
final class Json {

    private Json() {
    }

    static JSONObject event(int id, String kind, String label, int track, String created) throws JSONException {
        return new JSONObject()
                .put("id", id)
                .put("device", 1)
                .put("device_name", "desk-0399")
                .put("kind", kind)
                .put("label", label)
                .put("track_id", track)
                .put("title", label + " #" + track + " (0399)")
                .put("created", created)
                .put("seen_at", JSONObject.NULL)
                .put("mode", "home")
                .put("is_alert", false)
                .put("checked", false)
                .put("checked_at", JSONObject.NULL)
                .put("image_url", "http://10.0.2.2:8000/api_root/events/" + id + "/image/")
                .put("thumbnail_url", "http://10.0.2.2:8000/api_root/events/" + id + "/thumbnail/");
    }

    static EventItem item(int id, String kind, String label, int track, String created) throws JSONException {
        return EventItem.fromJson(event(id, kind, label, track, created));
    }
}
