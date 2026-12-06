package com.woojin.deskguard;

import android.os.Bundle;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.CompoundButton;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.fragment.app.Fragment;
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout;

import com.google.android.material.materialswitch.MaterialSwitch;
import com.google.android.material.snackbar.Snackbar;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 설정 (F2 감시 설정 원격 반영)
 * 감시할 물건·사람 흐림을 바꾸면 바로 PATCH /api_root/devices/{id}/ 로 저장하고,
 * 엣지는 5초마다 보내는 heartbeat 응답으로 새 설정을 받아 재시작 없이 적용한다.
 */
public class SettingsFragment extends Fragment implements MainActivity.Reloadable {

    private final Tasks tasks = new Tasks();
    private final Map<String, CheckBox> boxes = new LinkedHashMap<>();
    private final CompoundButton.OnCheckedChangeListener onBlur = (button, checked) -> saveBlur(checked);

    private Prefs prefs;
    private DeskGuardApi api;
    private SwipeRefreshLayout swipe;
    private LinearLayout watchList;
    private Button watchMore;
    private MaterialSwitch blurSwitch;
    private TextView viewerNote;
    private TextView valueDevice;
    private TextView valueAccount;

    private Device device;
    private boolean expanded;       // COCO 80종 모두 보기
    private boolean saving;
    private boolean saveAgain;      // 저장 중에 또 바꾸면 끝난 뒤 한 번 더 저장 (순서가 뒤바뀌지 않게)
    private boolean ignoreChecks;   // 코드로 체크를 되돌릴 때는 저장하지 않음

    @Nullable
    @Override
    public View onCreateView(@NonNull LayoutInflater inflater, @Nullable ViewGroup container,
                             @Nullable Bundle savedInstanceState) {
        return inflater.inflate(R.layout.fragment_settings, container, false);
    }

    @Override
    public void onViewCreated(@NonNull View view, @Nullable Bundle savedInstanceState) {
        prefs = new Prefs(requireContext());
        api = prefs.api();
        swipe = view.findViewById(R.id.swipe);
        watchList = view.findViewById(R.id.watch_list);
        watchMore = view.findViewById(R.id.watch_more);
        blurSwitch = view.findViewById(R.id.blur_switch);
        viewerNote = view.findViewById(R.id.viewer_note);
        valueDevice = view.findViewById(R.id.value_device);
        valueAccount = view.findViewById(R.id.value_account);
        ((TextView) view.findViewById(R.id.value_server)).setText(Net.authority(prefs.server()));
        ((TextView) view.findViewById(R.id.value_poll)).setText(R.string.settings_poll_value);
        view.findViewById(R.id.logout).setOnClickListener(v -> ((MainActivity) requireActivity()).logout());

        blurSwitch.setEnabled(false);
        watchMore.setOnClickListener(v -> {
            expanded = !expanded;
            if (device != null) buildWatchList();
        });
        swipe.setColorSchemeResources(R.color.brand);
        swipe.setOnRefreshListener(this::reload);
        reload();
    }

    @Override
    public void onResume() {
        super.onResume();
        ((MainActivity) requireActivity()).setHeader(getString(R.string.header_settings),
                getString(R.string.header_settings_sub, prefs.username()));
    }

    @Override
    public void onDestroyView() {
        tasks.cancelAll();
        super.onDestroyView();
    }

    @Override
    public void reload() {
        swipe.setRefreshing(true);
        int id = prefs.deviceId();
        tasks.run(new BackgroundTask<Device>() {
            @Override
            protected Device doInBackground() throws Exception {
                return api.device(id);
            }

            @Override
            protected void onPostExecute(Device result) {
                swipe.setRefreshing(false);
                show(result);
            }

            @Override
            protected void onError(Exception e) {
                swipe.setRefreshing(false);
                showError(e);
            }
        });
    }

    private void show(Device d) {
        device = d;
        prefs.saveDevice(d);
        viewerNote.setVisibility(d.isOwner ? View.GONE : View.VISIBLE);
        valueDevice.setText(getString(R.string.settings_device_value, d.name,
                getString(d.online ? R.string.settings_online : R.string.settings_offline)));
        valueAccount.setText(getString(d.isOwner ? R.string.settings_owner : R.string.settings_viewer_account,
                prefs.username()));
        blurSwitch.setOnCheckedChangeListener(null);
        blurSwitch.setChecked(d.blurPerson);
        blurSwitch.setOnCheckedChangeListener(onBlur);
        blurSwitch.setEnabled(d.isOwner);
        buildWatchList();
    }

    private void buildWatchList() {
        watchList.removeAllViews();
        boxes.clear();
        LayoutInflater inflater = getLayoutInflater();
        for (String label : Labels.settingsVisible(device.watchLabels, expanded)) {
            View row = inflater.inflate(R.layout.item_watch, watchList, false);
            ((TextView) row.findViewById(R.id.name)).setText(Labels.ko(label));
            ((TextView) row.findViewById(R.id.label)).setText(label);
            CheckBox box = row.findViewById(R.id.check);
            box.setChecked(device.watchLabels.contains(label));
            box.setEnabled(device.isOwner);
            box.setOnCheckedChangeListener((button, checked) -> onWatchChanged(box, checked));
            row.setOnClickListener(v -> {
                if (box.isEnabled()) box.toggle();
            });
            boxes.put(label, box);
            watchList.addView(row);
        }
        watchMore.setText(expanded ? R.string.settings_less : R.string.settings_more);
    }

    /** 체크 상태 기준 감시 목록 (접혀서 안 보이는 것은 서버 값 그대로) */
    private List<String> checkedLabels() {
        List<String> labels = new ArrayList<>();
        for (String label : Labels.settingsOrder()) {
            CheckBox box = boxes.get(label);
            boolean on = box != null ? box.isChecked() : device.watchLabels.contains(label);
            if (on) labels.add(label);
        }
        return labels;
    }

    private void onWatchChanged(CheckBox box, boolean checked) {
        if (ignoreChecks) return;
        if (!checked && checkedLabels().isEmpty()) {
            ignoreChecks = true;
            box.setChecked(true);
            ignoreChecks = false;
            Toast.makeText(requireContext(), R.string.settings_need_one, Toast.LENGTH_SHORT).show();
            return;
        }
        saveWatchLabels();
    }

    private void saveWatchLabels() {
        if (saving) {
            saveAgain = true;
            return;
        }
        List<String> labels = checkedLabels();
        saving = true;
        tasks.run(new BackgroundTask<Device>() {
            @Override
            protected Device doInBackground() throws Exception {
                JSONObject changes = new JSONObject().put("watch_labels", new JSONArray(labels));
                return api.updateDevice(prefs.deviceId(), changes);
            }

            @Override
            protected void onPostExecute(Device d) {
                saving = false;
                device = d;
                prefs.saveDevice(d);
                if (saveAgain) {
                    saveAgain = false;
                    saveWatchLabels();
                } else {
                    saved();
                }
            }

            @Override
            protected void onError(Exception e) {
                saving = false;
                saveAgain = false;
                showError(e);
                reload();                       // 서버에 실제로 저장된 상태로 되돌림
            }
        });
    }

    /** F3 : 재실 모드에서 사진 속 사람 흐리게 */
    private void saveBlur(boolean blur) {
        blurSwitch.setEnabled(false);
        tasks.run(new BackgroundTask<Device>() {
            @Override
            protected Device doInBackground() throws Exception {
                return api.updateDevice(prefs.deviceId(), new JSONObject().put("blur_person", blur));
            }

            @Override
            protected void onPostExecute(Device d) {
                device = d;
                prefs.saveDevice(d);
                blurSwitch.setEnabled(true);
                saved();
            }

            @Override
            protected void onError(Exception e) {
                blurSwitch.setOnCheckedChangeListener(null);
                blurSwitch.setChecked(!blur);
                blurSwitch.setOnCheckedChangeListener(onBlur);
                blurSwitch.setEnabled(true);
                showError(e);
            }
        });
    }

    private void saved() {
        Snackbar.make(requireView(), R.string.settings_saved, Snackbar.LENGTH_SHORT).show();
    }

    private void showError(Exception e) {
        if (Errors.unauthorized(e)) {
            ((MainActivity) requireActivity()).onUnauthorized();
            return;
        }
        Toast.makeText(requireContext(), Errors.message(requireContext(), e, prefs.server()), Toast.LENGTH_LONG).show();
    }
}
