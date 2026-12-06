package com.woojin.deskguard;

import android.Manifest;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.widget.Toast;

import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.app.NotificationManagerCompat;
import androidx.fragment.app.Fragment;

import com.google.android.material.appbar.MaterialToolbar;
import com.google.android.material.bottomnavigation.BottomNavigationView;

import java.util.Map;

/** 로그인 후 첫 화면 : 아래 탭 4개 (홈 · 타임라인 · 물건 · 설정) */
public class MainActivity extends AppCompatActivity {

    /** 탭을 다시 누르거나 권한을 받은 뒤 새로 불러오기 */
    public interface Reloadable {
        void reload();
    }

    private Prefs prefs;
    private MaterialToolbar toolbar;

    private final ActivityResultLauncher<String> notificationPermission =
            registerForActivityResult(new ActivityResultContracts.RequestPermission(), granted -> {
            });

    private final ActivityResultLauncher<String[]> startPermissions =
            registerForActivityResult(new ActivityResultContracts.RequestMultiplePermissions(), this::onPermissions);

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = new Prefs(this);
        if (!prefs.loggedIn()) {
            openLogin();
            return;
        }
        Screens.edgeToEdge(this);
        setContentView(R.layout.activity_main);
        toolbar = findViewById(R.id.toolbar);
        Screens.applyInsets(findViewById(R.id.main), toolbar, false);   // 아래 탭이 내비게이션바 여백을 직접 줌

        BottomNavigationView nav = findViewById(R.id.bottom_nav);
        nav.setOnItemSelectedListener(item -> {
            showTab(item.getItemId());
            return true;
        });
        nav.setOnItemReselectedListener(item -> reloadCurrentTab());
        if (savedInstanceState == null) showTab(R.id.nav_home);
        askStartPermissions();
    }

    private void showTab(int id) {
        Fragment fragment;
        if (id == R.id.nav_timeline) fragment = new TimelineFragment();
        else if (id == R.id.nav_items) fragment = new ItemsFragment();
        else if (id == R.id.nav_settings) fragment = new SettingsFragment();
        else fragment = new HomeFragment();
        getSupportFragmentManager().beginTransaction().replace(R.id.container, fragment).commit();
    }

    private void reloadCurrentTab() {
        Fragment current = getSupportFragmentManager().findFragmentById(R.id.container);
        if (current instanceof Reloadable) ((Reloadable) current).reload();
    }

    /** 탭마다 화면 위 제목을 바꿈 */
    public void setHeader(CharSequence title, CharSequence subtitle) {
        toolbar.setTitle(title);
        toolbar.setSubtitle(subtitle);
    }

    // ------------------------------------------------------------------ 권한

    /** 처음 열 때 : 로컬 서버면 로컬 네트워크 권한, Android 13+ 이면 알림 권한 */
    private void askStartPermissions() {
        boolean local = Net.needsLocalNetworkPermission(this, prefs.server());
        boolean notify = Build.VERSION.SDK_INT >= 33 && !Notifications.allowed(this);
        if (local && notify) {
            startPermissions.launch(new String[]{Net.PERMISSION_LOCAL_NETWORK, Manifest.permission.POST_NOTIFICATIONS});
        } else if (local) {
            startPermissions.launch(new String[]{Net.PERMISSION_LOCAL_NETWORK});
        } else if (notify) {
            startPermissions.launch(new String[]{Manifest.permission.POST_NOTIFICATIONS});
        }
    }

    private void onPermissions(Map<String, Boolean> result) {
        Boolean local = result.get(Net.PERMISSION_LOCAL_NETWORK);
        if (Boolean.TRUE.equals(local)) reloadCurrentTab();
        else if (Boolean.FALSE.equals(local)) toast(getString(R.string.err_local_network_denied));
    }

    /** 외출 모드를 켤 때 알림 권한이 없으면 한 번 더 요청 */
    public void askNotificationPermission() {
        if (Build.VERSION.SDK_INT >= 33 && !Notifications.allowed(this)) {
            notificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS);
        }
    }

    // ------------------------------------------------------------------ 로그인 상태

    /** 토큰이 서버에서 거부됨 -> 다시 로그인 */
    public void onUnauthorized() {
        toast(getString(R.string.err_401));
        logout();
    }

    public void logout() {
        AlertService.stop(this);
        NotificationManagerCompat.from(this).cancelAll();
        ImageLoader.clear();
        prefs.logout();
        openLogin();
    }

    private void openLogin() {
        startActivity(new Intent(this, LoginActivity.class)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK));
        finish();
    }

    private void toast(String message) {
        Toast.makeText(getApplicationContext(), message, Toast.LENGTH_LONG).show();
    }
}
