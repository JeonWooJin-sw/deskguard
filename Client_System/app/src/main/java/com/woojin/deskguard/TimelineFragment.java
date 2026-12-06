package com.woojin.deskguard;

import android.os.Bundle;
import android.text.TextUtils;
import android.view.LayoutInflater;
import android.view.Menu;
import android.view.View;
import android.view.ViewGroup;
import android.widget.CompoundButton;
import android.widget.PopupMenu;
import android.widget.TextView;
import android.widget.Toast;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.fragment.app.Fragment;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout;

import com.google.android.material.chip.Chip;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 타임라인 : 감지된 사진 목록 (GET /api_root/events/?device=&date=&label=&kind=&alert=)
 * 서버가 20개씩 나눠 주고(next 주소), 목록 끝 근처까지 내리면 다음 20개를 이어 붙인다.
 */
public class TimelineFragment extends Fragment implements MainActivity.Reloadable {

    private final Tasks tasks = new Tasks();
    private Prefs prefs;
    private DeskGuardApi api;
    private Chip chipToday;
    private Chip chipItem;
    private Chip chipGone;
    private Chip chipAlert;
    private TextView summary;
    private TextView empty;
    private SwipeRefreshLayout swipe;
    private TimelineAdapter adapter;

    private String label;           // null = 전체 물건
    private String nextUrl;
    private int total;
    private boolean loadingMore;
    private int generation;         // 조건을 바꾸면 늦게 도착한 이전 결과는 버림

    @Nullable
    @Override
    public View onCreateView(@NonNull LayoutInflater inflater, @Nullable ViewGroup container,
                             @Nullable Bundle savedInstanceState) {
        return inflater.inflate(R.layout.fragment_timeline, container, false);
    }

    @Override
    public void onViewCreated(@NonNull View view, @Nullable Bundle savedInstanceState) {
        prefs = new Prefs(requireContext());
        api = prefs.api();
        chipToday = view.findViewById(R.id.chip_today);
        chipItem = view.findViewById(R.id.chip_item);
        chipGone = view.findViewById(R.id.chip_gone);
        chipAlert = view.findViewById(R.id.chip_alert);
        summary = view.findViewById(R.id.summary);
        empty = view.findViewById(R.id.empty);
        swipe = view.findViewById(R.id.swipe);

        CompoundButton.OnCheckedChangeListener filter = (button, checked) -> reload();
        chipToday.setOnCheckedChangeListener(filter);
        chipGone.setOnCheckedChangeListener(filter);
        chipAlert.setOnCheckedChangeListener(filter);
        chipItem.setText(chipItemText());
        chipItem.setOnClickListener(v -> {
            chipItem.setChecked(label != null);     // 눌러도 선택 상태는 고른 물건에 따라
            showLabelMenu();
        });

        adapter = new TimelineAdapter(api, event -> startActivity(AlertActivity.intent(requireContext(), event.id)));
        RecyclerView list = view.findViewById(R.id.list);
        LinearLayoutManager layout = new LinearLayoutManager(requireContext());
        list.setLayoutManager(layout);
        list.setAdapter(adapter);
        list.addOnScrollListener(new RecyclerView.OnScrollListener() {
            @Override
            public void onScrolled(@NonNull RecyclerView recyclerView, int dx, int dy) {
                if (dy > 0 && layout.findLastVisibleItemPosition() >= adapter.getItemCount() - 4) loadMore();
            }
        });
        swipe.setColorSchemeResources(R.color.brand);
        swipe.setOnRefreshListener(this::reload);
        reload();
    }

    @Override
    public void onResume() {
        super.onResume();
        ((MainActivity) requireActivity()).setHeader(getString(R.string.header_timeline),
                getString(R.string.header_timeline_sub));
    }

    @Override
    public void onDestroyView() {
        tasks.cancelAll();
        super.onDestroyView();
    }

    /** 칩 상태 -> 서버 목록 조건 */
    private Map<String, String> params() {
        Map<String, String> params = new LinkedHashMap<>();
        params.put("device", String.valueOf(prefs.deviceId()));
        if (chipToday.isChecked()) params.put("date", TimeText.today());
        if (label != null) params.put("label", label);
        if (chipGone.isChecked()) params.put("kind", EventItem.DISAPPEAR);
        if (chipAlert.isChecked()) params.put("alert", "1");
        return params;
    }

    @Override
    public void reload() {
        int gen = ++generation;
        nextUrl = null;
        loadingMore = false;
        swipe.setRefreshing(true);
        Map<String, String> params = params();
        tasks.run(new BackgroundTask<EventPage>() {
            @Override
            protected EventPage doInBackground() throws Exception {
                return api.events(params);
            }

            @Override
            protected void onPostExecute(EventPage page) {
                if (gen != generation) return;
                swipe.setRefreshing(false);
                total = page.count;
                nextUrl = page.next;
                adapter.set(page.results, footerText());
                summary.setText(getString(R.string.timeline_summary, describe(), total));
                empty.setText(R.string.timeline_empty);
                empty.setVisibility(page.results.isEmpty() ? View.VISIBLE : View.GONE);
            }

            @Override
            protected void onError(Exception e) {
                if (gen != generation) return;
                swipe.setRefreshing(false);
                if (Errors.unauthorized(e)) {
                    ((MainActivity) requireActivity()).onUnauthorized();
                    return;
                }
                adapter.set(new ArrayList<>(), "");
                empty.setText(Errors.message(requireContext(), e, prefs.server()));
                empty.setVisibility(View.VISIBLE);
            }
        });
    }

    /** 다음 20개 (서버가 준 next 주소) */
    private void loadMore() {
        if (loadingMore || nextUrl == null) return;
        loadingMore = true;
        int gen = generation;
        String url = nextUrl;
        adapter.setFooter(getString(R.string.timeline_footer_loading));
        tasks.run(new BackgroundTask<EventPage>() {
            @Override
            protected EventPage doInBackground() throws Exception {
                return api.eventsPage(url);
            }

            @Override
            protected void onPostExecute(EventPage page) {
                if (gen != generation) return;
                loadingMore = false;
                nextUrl = page.next;
                adapter.add(page.results, footerText());
            }

            @Override
            protected void onError(Exception e) {
                if (gen != generation) return;
                loadingMore = false;
                adapter.setFooter(footerText());
                Toast.makeText(requireContext(), Errors.message(requireContext(), e, prefs.server()),
                        Toast.LENGTH_SHORT).show();
            }
        });
    }

    private String footerText() {
        if (total == 0) return "";
        return nextUrl != null ? getString(R.string.timeline_footer_more)
                : getString(R.string.timeline_footer_end, total);
    }

    /** "오늘 · 휴대폰 · 사라짐만" */
    private String describe() {
        List<String> parts = new ArrayList<>();
        parts.add(getString(chipToday.isChecked() ? R.string.chip_today : R.string.timeline_all_days));
        parts.add(label == null ? getString(R.string.chip_all_items) : Labels.ko(label));
        if (chipGone.isChecked()) parts.add(getString(R.string.chip_gone_only));
        if (chipAlert.isChecked()) parts.add(getString(R.string.chip_alert_only));
        return TextUtils.join(" · ", parts);
    }

    private String chipItemText() {
        return (label == null ? getString(R.string.chip_all_items) : Labels.ko(label)) + " ▾";
    }

    /** "전체 물건 ▾" : 감시 중인 물건 + 사람 중에서 고르기 */
    private void showLabelMenu() {
        List<String> labels = prefs.watchLabels();
        if (!labels.contains("person")) labels.add("person");
        PopupMenu menu = new PopupMenu(requireContext(), chipItem);
        menu.getMenu().add(Menu.NONE, 0, 0, R.string.chip_all_items);
        for (int i = 0; i < labels.size(); i++) {
            menu.getMenu().add(Menu.NONE, i + 1, i + 1, Labels.ko(labels.get(i)));
        }
        menu.setOnMenuItemClickListener(item -> {
            int index = item.getItemId();
            label = index == 0 ? null : labels.get(index - 1);
            chipItem.setText(chipItemText());
            chipItem.setChecked(label != null);
            reload();
            return true;
        });
        menu.show();
    }
}
