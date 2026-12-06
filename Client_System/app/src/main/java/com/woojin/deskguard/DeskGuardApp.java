package com.woojin.deskguard;

import android.app.Application;

public class DeskGuardApp extends Application {

    @Override
    public void onCreate() {
        super.onCreate();
        Notifications.createChannels(this);
    }
}
