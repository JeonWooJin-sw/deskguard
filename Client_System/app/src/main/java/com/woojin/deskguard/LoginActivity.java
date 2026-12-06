package com.woojin.deskguard;

import android.content.Intent;
import android.os.Bundle;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ProgressBar;
import android.widget.TextView;

import androidx.activity.EdgeToEdge;
import androidx.activity.result.ActivityResultLauncher;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.appcompat.app.AppCompatActivity;
import androidx.core.graphics.Insets;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowInsetsCompat;

import java.util.List;

/**
 * 로그인 (POST /api-token-auth/) -> 토큰 저장 -> 볼 수 있는 책상 카메라 고르기 (GET /api_root/devices/)
 * 토큰과 비밀번호는 코드에 넣지 않는다. 비밀번호는 저장하지 않고 토큰만 SharedPreferences 에 둔다.
 */
public class LoginActivity extends AppCompatActivity {

    /** 로그인 결과 */
    private static class Login {
        final String token;
        final Device device;

        Login(String token, Device device) {
            this.token = token;
            this.device = device;
        }
    }

    private final Tasks tasks = new Tasks();
    private Prefs prefs;
    private EditText server;
    private EditText username;
    private EditText password;
    private Button login;
    private ProgressBar progress;
    private TextView error;

    private final ActivityResultLauncher<String> localNetwork =
            registerForActivityResult(new ActivityResultContracts.RequestPermission(), granted -> {
                if (Boolean.TRUE.equals(granted)) login();
                else error.setText(R.string.err_local_network_denied);
            });

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
        setContentView(R.layout.activity_login);
        ViewCompat.setOnApplyWindowInsetsListener(findViewById(R.id.root), (v, insets) -> {
            Insets bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.ime());
            v.setPadding(bars.left, bars.top, bars.right, bars.bottom);
            return insets;
        });

        prefs = new Prefs(this);
        server = findViewById(R.id.server);
        username = findViewById(R.id.username);
        password = findViewById(R.id.password);
        login = findViewById(R.id.login);
        progress = findViewById(R.id.progress);
        error = findViewById(R.id.error);

        server.setText(prefs.server());
        username.setText(prefs.username());
        findViewById(R.id.btn_cloud).setOnClickListener(v -> server.setText(Prefs.CLOUD_SERVER));
        findViewById(R.id.btn_local).setOnClickListener(v -> server.setText(Prefs.LOCAL_SERVER));
        login.setOnClickListener(v -> tryLogin());
        password.setOnEditorActionListener((v, actionId, event) -> {
            tryLogin();
            return true;
        });
    }

    @Override
    protected void onDestroy() {
        tasks.cancelAll();
        super.onDestroy();
    }

    private static String text(EditText field) {
        return field.getText() == null ? "" : field.getText().toString().trim();
    }

    private void tryLogin() {
        if (text(server).isEmpty() || text(username).isEmpty() || text(password).isEmpty()) {
            error.setText(R.string.login_empty);
            return;
        }
        // 에뮬레이터에서 내 컴퓨터 서버(10.0.2.2)에 접속하려면 Android 17 부터 권한 필요
        if (Net.needsLocalNetworkPermission(this, text(server))) {
            localNetwork.launch(Net.PERMISSION_LOCAL_NETWORK);
            return;
        }
        login();
    }

    private void login() {
        String url = DeskGuardApi.trimSlash(text(server));
        String user = text(username);
        String pass = password.getText() == null ? "" : password.getText().toString();
        setBusy(true);
        tasks.run(new BackgroundTask<Login>() {
            @Override
            protected Login doInBackground() throws Exception {
                String token = new DeskGuardApi(url, null).login(user, pass);
                List<Device> devices = new DeskGuardApi(url, token).devices();
                return new Login(token, Device.pick(devices));
            }

            @Override
            protected void onPostExecute(Login result) {
                setBusy(false);
                if (result.device == null) {
                    error.setText(R.string.login_no_device);
                    return;
                }
                prefs.saveLogin(url, user, result.token, result.device);
                startActivity(new Intent(LoginActivity.this, MainActivity.class));
                finish();
            }

            @Override
            protected void onError(Exception e) {
                setBusy(false);
                boolean wrong = e instanceof DeskGuardApi.ApiException && ((DeskGuardApi.ApiException) e).code == 400;
                error.setText(wrong ? getString(R.string.login_wrong) : Errors.message(LoginActivity.this, e, url));
            }
        });
    }

    private void setBusy(boolean busy) {
        login.setEnabled(!busy);
        progress.setVisibility(busy ? View.VISIBLE : View.GONE);
        if (busy) error.setText("");
    }
}
