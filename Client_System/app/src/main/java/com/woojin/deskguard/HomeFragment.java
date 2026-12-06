package com.woojin.deskguard;

import android.content.Context;
import android.graphics.Typeface;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.StyleSpan;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.CompoundButton;
import android.widget.TextView;
import android.widget.Toast;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.core.content.ContextCompat;
import androidx.fragment.app.Fragment;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout;

import com.google.android.material.card.MaterialCardView;
import com.google.android.material.materialswitch.MaterialSwitch;

import org.json.JSONObject;

/**
 * 홈 : 외출 모드 스위치(F1) + 새 경보 + 책상 위 물건 현황
 * GET /api_root/devices/{id}/ , GET /api_root/devices/{id}/status/
 * 화면이 보이는 동안 5초마다 다시 불러와서, 엣지가 감지한 변화가 당겨서 새로고침하지 않아도 보이게 했다.
 */
public class HomeFragment extends Fragment implements MainActivity.Reloadable {

    private static final long REFRESH_MS = 5000;

    /** 홈 화면을 한 번 그리는 데 필요한 것 */
    private static class Snapshot {
        final Device device;
        final DeviceStatus status;

        Snapshot(Device device, DeviceStatus status) {
            this.device = device;
            this.status = status;
        }
    }

    private final Tasks tasks = new Tasks();
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable autoRefresh = new Runnable() {
        @Override
        public void run() {
            load(false);
            handler.postDelayed(this, REFRESH_MS);
        }
    };
    private final CompoundButton.OnCheckedChangeListener onSwitch = (button, checked) -> changeMode(checked);

    private Prefs prefs;
    private DeskGuardApi api;
    private SwipeRefreshLayout swipe;
    private MaterialCardView modeCard;
    private MaterialSwitch awaySwitch;
    private TextView modeTitle;
    private TextView modeDesc;
    private TextView edgeState;
    private View alertBanner;
    private TextView alertText;
    private TextView alertTime;
    private TextView objectsTitle;
    private TextView objectsEmpty;
    private TextView watching;
    private TextView error;
    private ObjectAdapter adapter;

    private BackgroundTask<Snapshot> loading;
    private boolean saving;
    private int version;            // 모드를 바꾸면 증가 -> 그 전에 출발한 조회 결과는 버림
    private int latestAlertId = -1;

    @Nullable
    @Override
    public View onCreateView(@NonNull LayoutInflater inflater, @Nullable ViewGroup container,
                             @Nullable Bundle savedInstanceState) {
        return inflater.inflate(R.layout.fragment_home, container, false);
    }

    @Override
    public void onViewCreated(@NonNull View view, @Nullable Bundle savedInstanceState) {
        prefs = new Prefs(requireContext());
        api = prefs.api();
        swipe = view.findViewById(R.id.swipe);
        modeCard = view.findViewById(R.id.mode_card);
        awaySwitch = view.findViewById(R.id.away_switch);
        modeTitle = view.findViewById(R.id.mode_title);
        modeDesc = view.findViewById(R.id.mode_desc);
        edgeState = view.findViewById(R.id.edge_state);
        alertBanner = view.findViewById(R.id.alert_banner);
        alertText = view.findViewById(R.id.alert_text);
        alertTime = view.findViewById(R.id.alert_time);
        objectsTitle = view.findViewById(R.id.objects_title);
        objectsEmpty = view.findViewById(R.id.objects_empty);
        watching = view.findViewById(R.id.watching);
        error = view.findViewById(R.id.error);

        swipe.setColorSchemeResources(R.color.brand);
        swipe.setOnRefreshListener(() -> load(true));
        awaySwitch.setEnabled(false);               // 서버 값을 받기 전에는 못 누르게
        awaySwitch.setOnCheckedChangeListener(onSwitch);
        alertBanner.setOnClickListener(v -> {
            if (latestAlertId > 0) startActivity(AlertActivity.intent(requireContext(), latestAlertId));
        });

        adapter = new ObjectAdapter(api, object ->
                startActivity(ItemActivity.intent(requireContext(), object.label, object.trackId)));
        RecyclerView list = view.findViewById(R.id.objects);
        list.setLayoutManager(new LinearLayoutManager(requireContext()));
        list.setAdapter(adapter);
    }

    @Override
    public void onResume() {
        super.onResume();
        int sub = prefs.isOwner() ? R.string.header_home_sub : R.string.header_viewer;
        main().setHeader(getString(R.string.app_name), getString(sub, prefs.deviceName(), prefs.username()));
        handler.removeCallbacks(autoRefresh);
        handler.post(autoRefresh);
    }

    @Override
    public void onPause() {
        handler.removeCallbacks(autoRefresh);
        super.onPause();
    }

    @Override
    public void onDestroyView() {
        handler.removeCallbacks(autoRefresh);
        tasks.cancelAll();
        loading = null;
        super.onDestroyView();
    }

    @Override
    public void reload() {
        load(true);
    }

    private MainActivity main() {
        return (MainActivity) requireActivity();
    }

    private void load(boolean spinner) {
        if (saving || (loading != null && !loading.isFinished())) return;
        if (spinner) swipe.setRefreshing(true);
        int id = prefs.deviceId();
        int started = version;
        loading = new BackgroundTask<Snapshot>() {
            @Override
            protected Snapshot doInBackground() throws Exception {
                return new Snapshot(api.device(id), api.status(id));
            }

            @Override
            protected void onPostExecute(Snapshot result) {
                swipe.setRefreshing(false);
                if (started == version && !saving) show(result.device, result.status);
            }

            @Override
            protected void onError(Exception e) {
                swipe.setRefreshing(false);
                showError(e);
            }
        };
        tasks.run(loading);
    }

    private void show(Device device, DeviceStatus status) {
        Context ctx = requireContext();
        error.setVisibility(View.GONE);
        prefs.saveDevice(device);
        boolean away = device.isAway();

        // 외출 모드 카드 (켜져 있으면 빨간색)
        setSwitch(away);
        awaySwitch.setEnabled(device.isOwner);
        modeTitle.setTextColor(ContextCompat.getColor(ctx, away ? R.color.bad : R.color.ink));
        modeCard.setCardBackgroundColor(ContextCompat.getColor(ctx, away ? R.color.bad_soft : R.color.white));
        modeCard.setStrokeColor(ContextCompat.getColor(ctx, away ? R.color.bad_line : R.color.line));
        String desc;
        if (away) {
            desc = device.modeChanged.isEmpty() ? getString(R.string.mode_away)
                    : getString(R.string.mode_away_since, TimeText.hmOrDay(device.modeChanged));
        } else {
            desc = getString(device.blurPerson ? R.string.mode_home_blur : R.string.mode_home);
        }
        if (!device.isOwner) desc += "\n" + getString(R.string.viewer_only);
        modeDesc.setText(desc);

        // 엣지(책상 카메라)가 5초마다 heartbeat 를 보내므로 20초 안에 왔으면 연결됨
        if (device.online) {
            edgeState.setText(getString(R.string.edge_online, TimeText.ago(device.lastSeen, System.currentTimeMillis())));
        } else if (device.lastSeen.isEmpty()) {
            edgeState.setText(R.string.edge_never);
        } else {
            edgeState.setText(getString(R.string.edge_offline, TimeText.shortStamp(device.lastSeen)));
        }
        edgeState.setCompoundDrawablesRelativeWithIntrinsicBounds(
                device.online ? R.drawable.bg_dot_on : R.drawable.bg_dot_off, 0, 0, 0);

        // 확인 안 한 경보
        EventItem alert = status.latestAlert;
        if (status.alertCount > 0 && alert != null) {
            latestAlertId = alert.id;
            SpannableStringBuilder text = new SpannableStringBuilder(getString(R.string.alert_banner, status.alertCount));
            text.setSpan(new StyleSpan(Typeface.BOLD), 0, text.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            text.append(" · ").append(alert.shortMessage());
            alertText.setText(text);
            alertTime.setText(TimeText.hm(alert.created) + " ›");
            alertBanner.setVisibility(View.VISIBLE);
        } else {
            latestAlertId = -1;
            alertBanner.setVisibility(View.GONE);
        }

        // 책상 위 물건 (사라진 것이 위)
        adapter.submit(status.objects);
        objectsTitle.setText(status.goneCount > 0
                ? getString(R.string.objects_title_gone, status.presentCount, status.goneCount)
                : getString(R.string.objects_title, status.presentCount));
        objectsEmpty.setVisibility(status.objects.isEmpty() ? View.VISIBLE : View.GONE);
        watching.setText(getString(R.string.watching_footer, device.watchSummary()));

        // F1 : 외출 모드인 동안 새 경보 확인 서비스를 켜 둠 (웹에서 모드를 바꿔도 따라감)
        syncAlertService(away);
    }

    private void syncAlertService(boolean away) {
        if (away && !AlertService.isRunning()) AlertService.start(requireContext());
        else if (!away && AlertService.isRunning()) AlertService.stop(requireContext());
    }

    /** F1 : 외출 모드 켜기/끄기 -> PATCH /api_root/devices/{id}/ {"mode": "away"} */
    private void changeMode(boolean away) {
        if (away) main().askNotificationPermission();
        saving = true;
        version++;
        awaySwitch.setEnabled(false);
        tasks.run(new BackgroundTask<Device>() {
            @Override
            protected Device doInBackground() throws Exception {
                JSONObject changes = new JSONObject().put("mode", away ? Device.MODE_AWAY : Device.MODE_HOME);
                return api.updateDevice(prefs.deviceId(), changes);
            }

            @Override
            protected void onPostExecute(Device device) {
                saving = false;
                awaySwitch.setEnabled(true);
                syncAlertService(device.isAway());
                toast(getString(device.isAway() ? R.string.toast_away_on : R.string.toast_away_off));
                load(false);
            }

            @Override
            protected void onError(Exception e) {
                saving = false;
                awaySwitch.setEnabled(true);
                setSwitch(!away);
                showError(e);
            }
        });
    }

    /** 코드로 스위치를 바꿀 때는 리스너가 불리지 않게 */
    private void setSwitch(boolean checked) {
        awaySwitch.setOnCheckedChangeListener(null);
        awaySwitch.setChecked(checked);
        awaySwitch.setOnCheckedChangeListener(onSwitch);
    }

    private void showError(Exception e) {
        if (Errors.unauthorized(e)) {
            main().onUnauthorized();
            return;
        }
        error.setText(Errors.message(requireContext(), e, prefs.server()));
        error.setVisibility(View.VISIBLE);
    }

    private void toast(String message) {
        Toast.makeText(requireContext(), message, Toast.LENGTH_SHORT).show();
    }
}
