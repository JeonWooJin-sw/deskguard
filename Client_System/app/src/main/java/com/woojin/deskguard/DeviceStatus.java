package com.woojin.deskguard;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/** 책상 위 물건 현황 (GET /api_root/devices/{id}/status/) */
public class DeviceStatus {

    /** 물건 하나의 지금 상태 */
    public static class ObjectState {
        public final String label;
        public final int trackId;
        public final boolean present;
        public final String since;
        public final String seenAt;
        public final int eventId;
        public final boolean isAlert;
        public final String thumbnailUrl;

        public ObjectState(String label, int trackId, boolean present, String since, String seenAt, int eventId,
                           boolean isAlert, String thumbnailUrl) {
            this.label = label;
            this.trackId = trackId;
            this.present = present;
            this.since = since;
            this.seenAt = seenAt;
            this.eventId = eventId;
            this.isAlert = isAlert;
            this.thumbnailUrl = thumbnailUrl;
        }

        static ObjectState fromJson(JSONObject json) throws JSONException {
            return new ObjectState(
                    json.getString("label"),
                    json.getInt("track_id"),
                    "present".equals(json.optString("state")),
                    json.optString("since", ""),
                    json.isNull("seen_at") ? "" : json.optString("seen_at", ""),
                    json.optInt("event_id", -1),
                    json.optBoolean("is_alert", false),
                    json.optString("thumbnail_url", ""));
        }

        public String nameKo() {
            return Labels.name(label, trackId);
        }
    }

    public final String mode;
    public final boolean online;
    public final String lastSeen;
    public final int presentCount;
    public final int goneCount;
    public final int alertCount;
    public final EventItem latestAlert;
    public final List<ObjectState> objects;

    public DeviceStatus(String mode, boolean online, String lastSeen, int presentCount, int goneCount, int alertCount,
                        EventItem latestAlert, List<ObjectState> objects) {
        this.mode = mode;
        this.online = online;
        this.lastSeen = lastSeen;
        this.presentCount = presentCount;
        this.goneCount = goneCount;
        this.alertCount = alertCount;
        this.latestAlert = latestAlert;
        this.objects = objects;
    }

    public static DeviceStatus fromJson(JSONObject json) throws JSONException {
        List<ObjectState> objects = new ArrayList<>();
        JSONArray array = json.optJSONArray("objects");
        if (array != null) {
            for (int i = 0; i < array.length(); i++) objects.add(ObjectState.fromJson(array.getJSONObject(i)));
        }
        JSONObject alert = json.optJSONObject("latest_alert");
        return new DeviceStatus(
                json.optString("mode", Device.MODE_HOME),
                json.optBoolean("online", false),
                json.isNull("last_seen") ? "" : json.optString("last_seen", ""),
                json.optInt("present_count", 0),
                json.optInt("gone_count", 0),
                json.optInt("alert_count", 0),
                alert == null ? null : EventItem.fromJson(alert),
                objects);
    }
}
