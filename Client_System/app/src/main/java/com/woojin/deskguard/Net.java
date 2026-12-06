package com.woojin.deskguard;

import android.content.Context;
import android.content.pm.PackageManager;
import android.os.Build;

import androidx.core.content.ContextCompat;

import java.net.URI;
import java.net.URISyntaxException;

/**
 * 서버 주소 다루기
 * Android 17(API 37)부터 로컬 네트워크(에뮬레이터의 10.0.2.2, 같은 와이파이의 PC)에 접속하려면
 * ACCESS_LOCAL_NETWORK 권한을 받아야 해서, 주소가 로컬인지 판단한다 (공통평가 02 앱에서 쓰던 방식).
 */
public final class Net {

    public static final String PERMISSION_LOCAL_NETWORK = "android.permission.ACCESS_LOCAL_NETWORK";
    public static final int API_LOCAL_NETWORK = 37;

    private Net() {
    }

    static URI parse(String url) {
        if (url == null) return null;
        try {
            return new URI(url.trim());
        } catch (URISyntaxException e) {
            return null;
        }
    }

    /** "http://10.0.2.2:8000" -> "10.0.2.2" */
    public static String host(String url) {
        URI uri = parse(url);
        return uri == null || uri.getHost() == null ? "" : uri.getHost();
    }

    /** 화면 표시용 "10.0.2.2:8000", "woojin123123.pythonanywhere.com" */
    public static String authority(String url) {
        URI uri = parse(url);
        return uri == null || uri.getAuthority() == null ? String.valueOf(url) : uri.getAuthority();
    }

    /** 사설 IP(10.x, 172.16~31.x, 192.168.x), localhost 이면 로컬 네트워크 */
    public static boolean isLocalAddress(String url) {
        String host = host(url);
        if (host.isEmpty()) return false;
        return host.equals("localhost") || host.endsWith(".local")
                || host.startsWith("127.") || host.startsWith("10.") || host.startsWith("192.168.")
                || host.matches("172\\.(1[6-9]|2\\d|3[01])\\..*");
    }

    /** 로컬 서버인데 아직 권한이 없으면 true (이때는 먼저 권한을 요청) */
    public static boolean needsLocalNetworkPermission(Context context, String url) {
        return Build.VERSION.SDK_INT >= API_LOCAL_NETWORK
                && isLocalAddress(url)
                && ContextCompat.checkSelfPermission(context, PERMISSION_LOCAL_NETWORK)
                != PackageManager.PERMISSION_GRANTED;
    }
}
