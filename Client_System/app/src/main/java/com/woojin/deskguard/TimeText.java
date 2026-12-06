package com.woojin.deskguard;

import java.text.ParseException;
import java.text.SimpleDateFormat;
import java.util.Calendar;
import java.util.Date;
import java.util.Locale;
import java.util.TimeZone;

/**
 * 서버 시각 문자열 다루기
 * 서버(Django, TIME_ZONE=Asia/Seoul)는 "2026-12-06T21:03:15.123456+09:00" 처럼 한국 시각으로 보낸다.
 */
public final class TimeText {

    private static final String[] WEEKDAYS = {"일", "월", "화", "수", "목", "금", "토"};
    /** 서버 날짜 기준 (휴대폰 시간대가 달라도 '오늘'을 서버와 같게) */
    static final TimeZone SERVER_ZONE = TimeZone.getTimeZone("Asia/Seoul");

    private TimeText() {
    }

    static boolean valid(String iso) {
        return iso != null && iso.length() >= 19 && iso.charAt(10) == 'T';
    }

    /** "21:03:15" */
    public static String time(String iso) {
        return valid(iso) ? iso.substring(11, 19) : "";
    }

    /** "21:03" */
    public static String hm(String iso) {
        return valid(iso) ? iso.substring(11, 16) : "";
    }

    /** "2026-12-06" */
    public static String day(String iso) {
        return valid(iso) ? iso.substring(0, 10) : "";
    }

    /** "12월 6일 (일)" */
    public static String dayHeader(String iso) {
        if (!valid(iso)) return "";
        int year = Integer.parseInt(iso.substring(0, 4));
        int month = Integer.parseInt(iso.substring(5, 7));
        int date = Integer.parseInt(iso.substring(8, 10));
        Calendar cal = Calendar.getInstance();
        cal.clear();
        cal.set(year, month - 1, date);
        return month + "월 " + date + "일 (" + WEEKDAYS[cal.get(Calendar.DAY_OF_WEEK) - 1] + ")";
    }

    /** 서버(한국) 날짜 기준 오늘 "2026-12-06" (서버 date 필터용) */
    public static String today() {
        return today(System.currentTimeMillis());
    }

    static String today(long now) {
        SimpleDateFormat format = new SimpleDateFormat("yyyy-MM-dd", Locale.US);
        format.setTimeZone(SERVER_ZONE);
        return format.format(new Date(now));
    }

    /** "2026-12-06T21:03:15.123456+09:00" -> 1970년부터 밀리초 (못 읽으면 -1) */
    public static long millis(String iso) {
        if (!valid(iso)) return -1;
        String rest = iso.substring(19);
        int fraction = 0;
        if (rest.startsWith(".")) {
            int end = 1;
            while (end < rest.length() && Character.isDigit(rest.charAt(end))) end++;
            fraction = Integer.parseInt((rest.substring(1, end) + "000").substring(0, 3));
            rest = rest.substring(end);
        }
        String offset = rest.isEmpty() || rest.equals("Z") ? "+00:00" : rest;
        SimpleDateFormat format = new SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss", Locale.US);
        format.setTimeZone(TimeZone.getTimeZone("GMT" + offset));
        try {
            Date date = format.parse(iso.substring(0, 19));
            return date == null ? -1 : date.getTime() + fraction;
        } catch (ParseException e) {
            return -1;
        }
    }

    /** 두 시각 사이 초 (사라짐 확정까지 걸린 시간 계산용, 못 읽으면 -1) */
    public static double secondsBetween(String from, String to) {
        long a = millis(from);
        long b = millis(to);
        if (a < 0 || b < 0) return -1;
        return (b - a) / 1000.0;
    }

    /** "방금", "3초 전", "2분 전", "1시간 전", 하루가 지나면 날짜 */
    public static String ago(String iso, long now) {
        long t = millis(iso);
        if (t < 0) return "";
        long sec = Math.max(0, (now - t) / 1000);
        if (sec < 3) return "방금";
        if (sec < 60) return sec + "초 전";
        if (sec < 3600) return (sec / 60) + "분 전";
        if (sec < 86400) return (sec / 3600) + "시간 전";
        return shortStamp(iso);
    }

    /** 오늘이면 "14:05", 아니면 "12-05 14:05" */
    public static String hmOrDay(String iso) {
        if (!valid(iso)) return "";
        if (day(iso).equals(today())) return hm(iso);
        return iso.substring(5, 10) + " " + hm(iso);
    }

    /** "2026-12-06T21:03:15+09:00" -> 오늘이면 "21:03:15", 아니면 "12-06 21:03" */
    public static String shortStamp(String iso) {
        if (!valid(iso)) return "";
        if (day(iso).equals(today())) return time(iso);
        return iso.substring(5, 10) + " " + hm(iso);
    }
}
