package com.woojin.deskguard;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.MalformedURLException;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * DeskGuard 서버 REST API (요구조건 3.2 : Image 목록, 획득을 위한 HTTP Restful API 사용)
 * 02 PhotoViewer 처럼 HttpURLConnection + org.json 사용. 네트워크 작업이라 백그라운드 스레드에서만 호출.
 *
 * POST  /api-token-auth/                 로그인 (토큰)
 * GET   /api_root/devices/               볼 수 있는 책상 카메라
 * GET   /api_root/devices/{id}/          설정 (감시 모드, 감시할 물건, 사람 흐림)
 * PATCH /api_root/devices/{id}/          설정 바꾸기 (F2)
 * GET   /api_root/devices/{id}/status/   책상 위 물건 현황
 * GET   /api_root/events/?...            감지 기록 (20개씩)
 * PATCH /api_root/events/{id}/           경보 확인 (F1)
 * GET   /api_root/events/{id}/image/     사진 (토큰 필요, F3)
 */
public class DeskGuardApi {

    private static final int CONNECT_TIMEOUT = 5000;
    private static final int READ_TIMEOUT = 15000;

    /** 서버가 2xx 가 아닌 응답을 준 경우 */
    public static class ApiException extends IOException {
        private static final long serialVersionUID = 1L;
        public final int code;

        public ApiException(int code, String body) {
            super("HTTP " + code + (body == null || body.isEmpty() ? "" : " " + body));
            this.code = code;
        }
    }

    private final String baseUrl;
    private final String token;

    public DeskGuardApi(String baseUrl, String token) {
        this.baseUrl = trimSlash(baseUrl);
        this.token = token;
    }

    static String trimSlash(String url) {
        String trimmed = url.trim();
        return trimmed.endsWith("/") ? trimmed.substring(0, trimmed.length() - 1) : trimmed;
    }

    /** "https://woojin123123.pythonanywhere.com" (경로 없이) */
    String origin() {
        try {
            URL base = new URL(baseUrl);
            return base.getProtocol() + "://" + base.getAuthority();
        } catch (MalformedURLException e) {
            return baseUrl;
        }
    }

    /**
     * 서버가 준 절대 주소(사진, 다음 페이지)를 로그인한 서버 주소 기준으로 맞춤.
     * 프록시 뒤의 서버가 https 를 http 로 알려 주면 토큰이 암호화 없이 나갈 수 있어서 막아 둠.
     */
    String sameServer(String url) {
        if (url == null || url.isEmpty()) return url;
        if (url.startsWith("/")) return origin() + url;
        try {
            URL target = new URL(url);
            URL base = new URL(baseUrl);
            if (!target.getHost().equalsIgnoreCase(base.getHost())) return url;
            return origin() + target.getFile();
        } catch (MalformedURLException e) {
            return url;
        }
    }

    /** 토큰은 로그인한 서버에만 보냄 */
    boolean isOurServer(String url) {
        try {
            return new URL(url).getHost().equalsIgnoreCase(new URL(baseUrl).getHost());
        } catch (MalformedURLException e) {
            return false;
        }
    }

    /** 목록 조건을 쿼리 문자열로 ("device=1&label=cell+phone") */
    static String query(Map<String, String> params) throws IOException {
        StringBuilder sb = new StringBuilder();
        for (Map.Entry<String, String> e : params.entrySet()) {
            if (e.getValue() == null || e.getValue().isEmpty()) continue;
            if (sb.length() > 0) sb.append('&');
            sb.append(URLEncoder.encode(e.getKey(), "UTF-8")).append('=')
                    .append(URLEncoder.encode(e.getValue(), "UTF-8"));
        }
        return sb.toString();
    }

    public String login(String username, String password) throws IOException, JSONException {
        String form = "username=" + URLEncoder.encode(username, "UTF-8")
                + "&password=" + URLEncoder.encode(password, "UTF-8");
        HttpURLConnection conn = open(baseUrl + "/api-token-auth/", "POST");
        try {
            send(conn, "application/x-www-form-urlencoded; charset=utf-8", form);
            return new JSONObject(read(conn)).getString("token");
        } finally {
            conn.disconnect();
        }
    }

    public List<Device> devices() throws IOException, JSONException {
        JSONArray array = new JSONArray(get(baseUrl + "/api_root/devices/"));
        List<Device> devices = new ArrayList<>();
        for (int i = 0; i < array.length(); i++) devices.add(Device.fromJson(array.getJSONObject(i)));
        return devices;
    }

    public Device device(int id) throws IOException, JSONException {
        return Device.fromJson(new JSONObject(get(baseUrl + "/api_root/devices/" + id + "/")));
    }

    /** F2 : 감시 모드·감시할 물건·사람 흐림 바꾸기 (엣지는 다음 heartbeat 때 받아 감) */
    public Device updateDevice(int id, JSONObject changes) throws IOException, JSONException {
        return Device.fromJson(new JSONObject(patch(baseUrl + "/api_root/devices/" + id + "/", changes)));
    }

    public DeviceStatus status(int deviceId) throws IOException, JSONException {
        return DeviceStatus.fromJson(new JSONObject(get(baseUrl + "/api_root/devices/" + deviceId + "/status/")));
    }

    public EventPage events(Map<String, String> params) throws IOException, JSONException {
        String q = query(params);
        return eventsPage(baseUrl + "/api_root/events/" + (q.isEmpty() ? "" : "?" + q));
    }

    /** 서버가 준 next 주소로 다음 20개 */
    public EventPage eventsPage(String url) throws IOException, JSONException {
        return EventPage.fromJson(new JSONObject(get(sameServer(url))));
    }

    public EventItem event(int id) throws IOException, JSONException {
        return EventItem.fromJson(new JSONObject(get(baseUrl + "/api_root/events/" + id + "/")));
    }

    public EventItem setChecked(int id, boolean checked) throws IOException, JSONException {
        JSONObject body = new JSONObject().put("checked", checked);
        return EventItem.fromJson(new JSONObject(patch(baseUrl + "/api_root/events/" + id + "/", body)));
    }

    /** 사진 받기 (F3 : 사진 주소도 토큰이 있어야 열림) - maxWidth 에 맞게 줄여서 디코딩 */
    public Bitmap image(String url, int maxWidth) throws IOException {
        if (url == null || url.isEmpty()) return null;
        HttpURLConnection conn = open(sameServer(url), "GET");
        try {
            int code = conn.getResponseCode();
            if (code != HttpURLConnection.HTTP_OK) throw new ApiException(code, "");
            try (InputStream is = conn.getInputStream()) {
                return decodeSampled(readBytes(is), maxWidth);
            }
        } finally {
            conn.disconnect();
        }
    }

    // ------------------------------------------------------------------

    private String get(String url) throws IOException {
        HttpURLConnection conn = open(url, "GET");
        try {
            return read(conn);
        } finally {
            conn.disconnect();
        }
    }

    private String patch(String url, JSONObject body) throws IOException {
        // 안드로이드 HttpURLConnection(OkHttp 기반)은 PATCH 를 지원함
        HttpURLConnection conn = open(url, "PATCH");
        try {
            send(conn, "application/json; charset=utf-8", body.toString());
            return read(conn);
        } finally {
            conn.disconnect();
        }
    }

    private HttpURLConnection open(String url, String method) throws IOException {
        HttpURLConnection conn = (HttpURLConnection) new URL(url).openConnection();
        conn.setRequestMethod(method);
        conn.setConnectTimeout(CONNECT_TIMEOUT);
        conn.setReadTimeout(READ_TIMEOUT);
        conn.setRequestProperty("Accept", "application/json");
        if (token != null && !token.isEmpty() && isOurServer(url)) {
            conn.setRequestProperty("Authorization", "Token " + token);
        }
        return conn;
    }

    private static void send(HttpURLConnection conn, String contentType, String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        conn.setDoOutput(true);
        conn.setRequestProperty("Content-Type", contentType);
        conn.setFixedLengthStreamingMode(bytes.length);
        try (OutputStream out = conn.getOutputStream()) {
            out.write(bytes);
        }
    }

    private static String read(HttpURLConnection conn) throws IOException {
        int code = conn.getResponseCode();
        InputStream stream = code >= 400 ? conn.getErrorStream() : conn.getInputStream();
        String body = "";
        if (stream != null) {
            try (InputStream is = stream) {
                body = new String(readBytes(is), StandardCharsets.UTF_8);
            }
        }
        if (code < 200 || code >= 300) {
            throw new ApiException(code, body.length() > 200 ? body.substring(0, 200) : body);
        }
        return body;
    }

    static byte[] readBytes(InputStream is) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        byte[] chunk = new byte[8192];
        int n;
        while ((n = is.read(chunk)) != -1) buffer.write(chunk, 0, n);
        return buffer.toByteArray();
    }

    /** 큰 사진을 그대로 디코딩하면 메모리 부족 -> 가로 reqWidth 이상을 유지하며 2배씩 줄임 */
    static Bitmap decodeSampled(byte[] data, int reqWidth) {
        BitmapFactory.Options options = new BitmapFactory.Options();
        options.inJustDecodeBounds = true;
        BitmapFactory.decodeByteArray(data, 0, data.length, options);
        if (options.outWidth <= 0) return null;
        options.inSampleSize = sampleSize(options.outWidth, reqWidth);
        options.inJustDecodeBounds = false;
        return BitmapFactory.decodeByteArray(data, 0, data.length, options);
    }

    static int sampleSize(int width, int reqWidth) {
        int sample = 1;
        if (reqWidth <= 0) return sample;
        while (width / (sample * 2) >= reqWidth) sample *= 2;
        return sample;
    }
}
