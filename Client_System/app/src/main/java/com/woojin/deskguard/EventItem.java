package com.woojin.deskguard;

import org.json.JSONException;
import org.json.JSONObject;

/** 감지 이벤트 1건 (GET /api_root/events/ 의 한 항목) */
public class EventItem {

    public static final String APPEAR = "appear";
    public static final String DISAPPEAR = "disappear";

    public final int id;
    public final int device;
    public final String deviceName;
    public final String kind;
    public final String label;
    public final int trackId;
    public final String title;
    public final String created;
    public final String seenAt;
    public final String position;           // 사진 속 위치 ("왼쪽 아래"), 엣지가 위치를 안 보냈으면 ""
    public final String mode;               // 이벤트가 생길 때의 감시 모드 (home / away)
    public final boolean isAlert;
    public boolean checked;
    public String checkedAt;
    public final String imageUrl;
    public final String thumbnailUrl;

    public EventItem(int id, int device, String deviceName, String kind, String label, int trackId, String title,
                     String created, String seenAt, String position, String mode, boolean isAlert, boolean checked,
                     String checkedAt,
                     String imageUrl, String thumbnailUrl) {
        this.id = id;
        this.device = device;
        this.deviceName = deviceName;
        this.kind = kind;
        this.label = label;
        this.trackId = trackId;
        this.title = title;
        this.created = created;
        this.seenAt = seenAt;
        this.position = position;
        this.mode = mode;
        this.isAlert = isAlert;
        this.checked = checked;
        this.checkedAt = checkedAt;
        this.imageUrl = imageUrl;
        this.thumbnailUrl = thumbnailUrl;
    }

    public static EventItem fromJson(JSONObject json) throws JSONException {
        return new EventItem(
                json.getInt("id"),
                json.optInt("device", -1),
                json.optString("device_name", ""),
                json.optString("kind", APPEAR),
                json.optString("label", ""),
                json.optInt("track_id", 0),
                json.optString("title", ""),
                json.optString("created", ""),
                json.isNull("seen_at") ? "" : json.optString("seen_at", ""),
                json.optString("position", ""),
                json.optString("mode", Device.MODE_HOME),
                json.optBoolean("is_alert", false),
                json.optBoolean("checked", false),
                json.isNull("checked_at") ? "" : json.optString("checked_at", ""),
                json.optString("image_url", ""),
                json.optString("thumbnail_url", ""));
    }

    public boolean isGone() {
        return DISAPPEAR.equals(kind);
    }

    /** "휴대폰 #2" */
    public String nameKo() {
        return isPerson() ? "사람" : Labels.name(label, trackId);
    }

    /** "나타남" / "사라짐" (사람은 "등장") */
    public String kindKo() {
        if (isPerson()) return "등장";
        return isGone() ? "사라짐" : "나타남";
    }

    public boolean isPerson() {
        return label.equals("person");
    }

    /** "외출" / "재실" */
    public String modeKo() {
        return Device.MODE_AWAY.equals(mode) ? "외출" : "재실";
    }

    /** 목록 제목 : "휴대폰 #2 사라짐", "사람 등장" */
    public String shortTitle() {
        return nameKo() + " " + kindKo();
    }

    /** 홈 경보 띠 : "휴대폰이 사라졌습니다" */
    public String shortMessage() {
        if (isPerson()) return "사람이 나타났습니다";
        String name = Labels.ko(label);
        return name + josa(name) + (isGone() ? " 사라졌습니다" : " 나타났습니다");
    }

    /** 알림 본문 : "휴대폰이 책상에서 사라졌습니다" */
    public String alertMessage() {
        if (isPerson()) return "외출 중에 책상에 사람이 나타났습니다";
        String name = Labels.ko(label);
        return name + josa(name) + (isGone() ? " 책상에서 사라졌습니다" : " 책상에 나타났습니다");
    }

    /** 물건별 기록 한 줄 : "나타남", "사라짐 (외출 · 경보)", 번호 전체를 볼 때는 "사라짐 #2 (재실 · 기록)" */
    public String historyText(boolean withNumber) {
        StringBuilder sb = new StringBuilder(kindKo());
        if (withNumber) sb.append(" #").append(trackId);
        if (isGone() || isAlert) {
            sb.append(" (").append(modeKo()).append(" · ").append(isAlert ? "경보" : "기록").append(')');
        }
        return sb.toString();
    }

    /** 받침이 있으면 "이", 없으면 "가" */
    static String josa(String word) {
        if (word == null || word.isEmpty()) return "이";
        char last = word.charAt(word.length() - 1);
        if (last < 0xAC00 || last > 0xD7A3) return "이";
        return (last - 0xAC00) % 28 == 0 ? "가" : "이";
    }
}
