package com.woojin.deskguard;

import android.content.Context;

import org.json.JSONException;

/** 예외를 화면에 보여줄 문장으로 */
public final class Errors {

    private Errors() {
    }

    public static String message(Context context, Exception e, String server) {
        if (e instanceof DeskGuardApi.ApiException) {
            int code = ((DeskGuardApi.ApiException) e).code;
            if (code == 401) return context.getString(R.string.err_401);
            if (code == 403) return context.getString(R.string.err_403);
            if (code == 404) return context.getString(R.string.err_404);
            return context.getString(R.string.err_http, code);
        }
        if (e instanceof JSONException) return context.getString(R.string.err_json);
        return context.getString(R.string.err_network, Net.authority(server));
    }

    /** 토큰이 더 이상 맞지 않음 (서버 DB를 새로 만들었거나 로그아웃됨) -> 다시 로그인 */
    public static boolean unauthorized(Exception e) {
        return e instanceof DeskGuardApi.ApiException && ((DeskGuardApi.ApiException) e).code == 401;
    }
}
