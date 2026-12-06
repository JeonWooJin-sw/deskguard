package com.woojin.deskguard;

import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.util.Log;

import androidx.core.content.ContextCompat;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * F1 : 외출 모드 동안 10초마다 새 경보를 확인해서 알림을 띄우는 포그라운드 서비스
 *
 * GET /api_root/events/?device=&alert=1&after=마지막으로 알린 번호
 * 앱 화면을 닫아도 동작하도록 서비스로 만들었다. 재실 모드로 바꾸면 멈춘다 (배터리·데이터 절약).
 * 서버에 푸시(FCM)를 붙이면 더 빠르지만, Firebase 설정 없이 지금 서버 구조로 구현했다.
 */
public class AlertService extends Service {

    static final long INTERVAL_MS = 10_000;
    private static final String TAG = "DeskGuardAlert";

    private static volatile boolean running;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private ExecutorService worker;
    private boolean ready;          // 처음 한 번은 지금까지의 경보 번호만 기억 (켜기 전 경보는 알리지 않음)

    public static void start(Context context) {
        ContextCompat.startForegroundService(context, new Intent(context, AlertService.class));
    }

    public static void stop(Context context) {
        context.stopService(new Intent(context, AlertService.class));
    }

    public static boolean isRunning() {
        return running;
    }

    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            worker.submit(AlertService.this::checkOnce);
            handler.postDelayed(this, INTERVAL_MS);
        }
    };

    @Override
    public void onCreate() {
        super.onCreate();
        running = true;
        worker = Executors.newSingleThreadExecutor();
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        Prefs prefs = new Prefs(this);
        if (!prefs.loggedIn()) {
            stopSelf();
            return START_NOT_STICKY;
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(Notifications.MONITOR_ID, Notifications.monitor(this, prefs.deviceName()),
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        } else {
            startForeground(Notifications.MONITOR_ID, Notifications.monitor(this, prefs.deviceName()));
        }
        handler.removeCallbacks(tick);
        handler.post(tick);
        return START_STICKY;
    }

    void checkOnce() {
        Prefs prefs = new Prefs(this);
        DeskGuardApi api = prefs.api();
        Map<String, String> params = new HashMap<>();
        params.put("device", String.valueOf(prefs.deviceId()));
        params.put("alert", "1");
        try {
            // 웹 화면이나 다른 휴대폰에서 재실 모드로 바꿨으면 이 서비스도 멈춤
            if (!api.device(prefs.deviceId()).isAway()) {
                handler.post(this::stopSelf);
                return;
            }
            if (!ready) {
                params.put("size", "1");
                List<EventItem> latest = api.events(params).results;
                prefs.setLastAlertId(Math.max(prefs.lastAlertId(), latest.isEmpty() ? 0 : latest.get(0).id));
                ready = true;
                return;
            }
            params.put("after", String.valueOf(prefs.lastAlertId()));
            List<EventItem> alerts = api.events(params).results;
            // 서버는 최신순 -> 오래된 것부터 알림
            for (int i = alerts.size() - 1; i >= 0; i--) {
                EventItem event = alerts.get(i);
                Notifications.showAlert(this, event, ImageLoader.loadSync(event.imageUrl, 960, api));
                prefs.setLastAlertId(Math.max(prefs.lastAlertId(), event.id));
                // 알림 지연 측정용 : 마지막으로 보인 시각(사라짐) / 엣지가 판단한 시각 -> 이 로그 시각
                Log.i(TAG, "알림 #" + event.id + " " + event.title + " 마지막 " + TimeText.time(event.seenAt)
                        + " 판단 " + TimeText.time(event.created));
            }
        } catch (DeskGuardApi.ApiException e) {
            Log.w(TAG, "경보 확인 실패 : " + e);
            if (e.code == 401 || e.code == 404) handler.post(this::stopSelf);   // 토큰 만료·기기 삭제
        } catch (Exception e) {
            Log.w(TAG, "경보 확인 실패 : " + e);       // 네트워크가 끊겨도 다음 주기에 다시 확인
        }
    }

    @Override
    public void onTimeout(int startId, int fgsType) {
        // Android 15+ : dataSync 서비스는 하루 6시간 제한 -> 시간이 다 되면 멈춤 (한계로 보고서에 적음)
        stopSelf();
    }

    @Override
    public void onDestroy() {
        running = false;
        handler.removeCallbacks(tick);
        worker.shutdownNow();
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
