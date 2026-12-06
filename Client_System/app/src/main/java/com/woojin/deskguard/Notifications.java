package com.woojin.deskguard;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.os.Build;

import androidx.core.app.NotificationCompat;
import androidx.core.app.NotificationManagerCompat;
import androidx.core.app.TaskStackBuilder;
import androidx.core.content.ContextCompat;

/** F1 : 경보 알림 */
public final class Notifications {

    public static final String CH_ALERTS = "alerts";
    public static final String CH_MONITOR = "monitor";
    public static final int MONITOR_ID = 1;

    private Notifications() {
    }

    public static void createChannels(Context context) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return;
        NotificationManager nm = context.getSystemService(NotificationManager.class);
        NotificationChannel alerts = new NotificationChannel(CH_ALERTS, context.getString(R.string.channel_alerts),
                NotificationManager.IMPORTANCE_HIGH);
        alerts.setDescription("외출 모드에서 물건이 사라지거나 사람이 나타나면 알림");
        NotificationChannel monitor = new NotificationChannel(CH_MONITOR, context.getString(R.string.channel_monitor),
                NotificationManager.IMPORTANCE_LOW);
        nm.createNotificationChannel(alerts);
        nm.createNotificationChannel(monitor);
    }

    public static boolean allowed(Context context) {
        return Build.VERSION.SDK_INT < 33
                || ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS)
                == PackageManager.PERMISSION_GRANTED;
    }

    /** 외출 모드 동안 떠 있는 알림 (포그라운드 서비스) */
    public static Notification monitor(Context context, String deviceName) {
        PendingIntent open = PendingIntent.getActivity(context, 0, new Intent(context, MainActivity.class),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        return new NotificationCompat.Builder(context, CH_MONITOR)
                .setSmallIcon(R.drawable.ic_notify)
                .setContentTitle(context.getString(R.string.monitor_title, deviceName))
                .setContentText(context.getString(R.string.monitor_text))
                .setContentIntent(open)
                .setOngoing(true)
                .setColor(ContextCompat.getColor(context, R.color.brand))
                .build();
    }

    /** 경보마다 다른 알림 번호 (확인하면 이 번호로 알림을 지움) */
    public static int alertId(int eventId) {
        return 1000 + eventId;
    }

    /** 경보 1건 알림. 누르면 경보 상세 화면 (뒤로 가면 홈) */
    public static void showAlert(Context context, EventItem event, Bitmap photo) {
        if (!allowed(context)) return;
        PendingIntent open = TaskStackBuilder.create(context)
                .addNextIntentWithParentStack(AlertActivity.intent(context, event.id))
                .getPendingIntent(event.id, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        NotificationCompat.Builder builder = new NotificationCompat.Builder(context, CH_ALERTS)
                .setSmallIcon(R.drawable.ic_notify)
                .setContentTitle(event.alertMessage())
                .setContentText(context.getString(R.string.notify_text, event.modeKo(), TimeText.time(event.created)))
                .setContentIntent(open)
                .setAutoCancel(true)
                .setPriority(NotificationCompat.PRIORITY_HIGH)
                .setCategory(NotificationCompat.CATEGORY_ALARM)
                .setColor(ContextCompat.getColor(context, R.color.bad));
        if (photo != null) {
            builder.setLargeIcon(photo)
                    .setStyle(new NotificationCompat.BigPictureStyle().bigPicture(photo).bigLargeIcon((Bitmap) null));
        }
        try {
            NotificationManagerCompat.from(context).notify(alertId(event.id), builder.build());
        } catch (SecurityException ignored) {
            // 알림 권한을 꺼 둔 경우
        }
    }
}
