package com.woojin.deskguard;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/** 책상 카메라 설정 (GET /api_root/devices/{id}/) */
public class Device {

    public static final String MODE_HOME = "home";
    public static final String MODE_AWAY = "away";

    public final int id;
    public final String name;
    public final String owner;
    public final boolean isOwner;
    public final String mode;
    public final String modeChanged;        // 마지막으로 모드를 바꾼 시각 ("14:05부터 감시 중")
    public final List<String> watchLabels;
    public final boolean blurPerson;
    public final boolean online;
    public final String lastSeen;

    public Device(int id, String name, String owner, boolean isOwner, String mode, String modeChanged,
                  List<String> watchLabels, boolean blurPerson, boolean online, String lastSeen) {
        this.id = id;
        this.name = name;
        this.owner = owner;
        this.isOwner = isOwner;
        this.mode = mode;
        this.modeChanged = modeChanged;
        this.watchLabels = watchLabels;
        this.blurPerson = blurPerson;
        this.online = online;
        this.lastSeen = lastSeen;
    }

    public boolean isAway() {
        return MODE_AWAY.equals(mode);
    }

    public static Device fromJson(JSONObject json) throws JSONException {
        List<String> labels = new ArrayList<>();
        JSONArray array = json.optJSONArray("watch_labels");
        if (array != null) {
            for (int i = 0; i < array.length(); i++) labels.add(array.getString(i));
        }
        return new Device(
                json.getInt("id"),
                json.optString("name", ""),
                json.optString("owner", ""),
                json.optBoolean("is_owner", false),
                json.optString("mode", MODE_HOME),
                json.isNull("mode_changed") ? "" : json.optString("mode_changed", ""),
                labels,
                json.optBoolean("blur_person", true),
                json.optBoolean("online", false),
                json.isNull("last_seen") ? "" : json.optString("last_seen", ""));
    }

    /** 로그인 후 볼 책상 카메라 : 본인 것이 있으면 그것, 없으면 공유받은 첫 번째 (조회용 계정) */
    public static Device pick(List<Device> devices) {
        for (Device device : devices) {
            if (device.isOwner) return device;
        }
        return devices.isEmpty() ? null : devices.get(0);
    }

    /** "휴대폰 · 노트북 · 책" (설정 화면 순서대로) */
    public String watchSummary() {
        StringBuilder sb = new StringBuilder();
        for (String label : Labels.settingsOrder()) {
            if (watchLabels.contains(label)) {
                if (sb.length() > 0) sb.append(" · ");
                sb.append(Labels.ko(label));
            }
        }
        return sb.toString();
    }
}
