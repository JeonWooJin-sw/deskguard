package com.woojin.deskguard;

import android.content.Context;
import android.content.SharedPreferences;
import android.text.TextUtils;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/** 로그인 정보·선택한 책상 카메라 저장 (토큰은 코드에 넣지 않고 로그인할 때 받아 저장) */
public class Prefs {

    public static final String CLOUD_SERVER = "https://woojin123123.pythonanywhere.com";
    // 에뮬레이터에서 내 컴퓨터(localhost)에 접속할 때는 10.0.2.2
    public static final String LOCAL_SERVER = "http://10.0.2.2:8000";

    private static final String NAME = "deskguard";
    private final SharedPreferences sp;

    public Prefs(Context context) {
        sp = context.getApplicationContext().getSharedPreferences(NAME, Context.MODE_PRIVATE);
    }

    public String server() {
        return sp.getString("server", CLOUD_SERVER);
    }

    public String token() {
        return sp.getString("token", "");
    }

    public String username() {
        return sp.getString("username", "");
    }

    public int deviceId() {
        return sp.getInt("device_id", -1);
    }

    public String deviceName() {
        return sp.getString("device_name", "");
    }

    public boolean isOwner() {
        return sp.getBoolean("is_owner", false);
    }

    /** 타임라인 물건 고르기 메뉴에 쓸 감시 물건 (홈·설정에서 기기를 불러올 때마다 저장) */
    public List<String> watchLabels() {
        String saved = sp.getString("watch_labels", "");
        if (saved.isEmpty()) return new ArrayList<>(Labels.DESK_ITEMS.subList(0, 10));
        return new ArrayList<>(Arrays.asList(saved.split(",")));
    }

    public boolean loggedIn() {
        return !token().isEmpty() && deviceId() > 0;
    }

    /** F1 : 알림을 이미 띄운 마지막 경보 번호 */
    public int lastAlertId() {
        return sp.getInt("last_alert_id", 0);
    }

    public void setLastAlertId(int id) {
        sp.edit().putInt("last_alert_id", id).apply();
    }

    public void saveLogin(String server, String username, String token, Device device) {
        sp.edit()
                .putString("server", server)
                .putString("username", username)
                .putString("token", token)
                .putInt("last_alert_id", 0)
                .apply();
        saveDevice(device);
    }

    public void saveDevice(Device device) {
        sp.edit()
                .putInt("device_id", device.id)
                .putString("device_name", device.name)
                .putBoolean("is_owner", device.isOwner)
                .putString("watch_labels", TextUtils.join(",", device.watchLabels))
                .apply();
    }

    public void logout() {
        // 다음 로그인 때 편하도록 서버 주소와 아이디는 남김
        sp.edit().remove("token").remove("device_id").remove("device_name").remove("is_owner")
                .remove("watch_labels").remove("last_alert_id").apply();
    }

    public DeskGuardApi api() {
        return new DeskGuardApi(server(), token());
    }
}
