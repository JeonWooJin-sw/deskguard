package com.woojin.deskguard;

import android.graphics.Color;
import android.view.View;

import androidx.activity.ComponentActivity;
import androidx.activity.EdgeToEdge;
import androidx.activity.SystemBarStyle;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

/** 화면 공통 : edge-to-edge (공통평가 02 앱과 같은 방식) */
public final class Screens {

    private Screens() {
    }

    /** 주황 툴바 위 상태바 글씨는 흰색, 아래 내비게이션바는 밝게 */
    public static void edgeToEdge(ComponentActivity activity) {
        EdgeToEdge.enable(activity, SystemBarStyle.dark(Color.TRANSPARENT),
                SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT));
    }

    /** 툴바는 상태바만큼 위 여백(높이도 그만큼 늘림), 화면은 좌우(와 아래) 시스템 바만큼 여백 */
    public static void applyInsets(View root, View toolbar, boolean padBottom) {
        int toolbarHeight = toolbar.getMinimumHeight();
        ViewCompat.setOnApplyWindowInsetsListener(root, (v, insets) -> {
            Insets bars = insets.getInsets(WindowInsetsCompat.Type.systemBars());
            v.setPadding(bars.left, 0, bars.right, padBottom ? bars.bottom : 0);
            toolbar.setPadding(0, bars.top, 0, 0);
            toolbar.setMinimumHeight(toolbarHeight + bars.top);
            return insets;
        });
    }
}
