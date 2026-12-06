package com.woojin.deskguard;

import android.os.Bundle;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;
import androidx.fragment.app.Fragment;
import androidx.recyclerview.widget.LinearLayoutManager;
import androidx.recyclerview.widget.RecyclerView;
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 물건 탭 : 오늘 감지한 물건 종류별 횟수 (GET /api_root/events/?device=&date=오늘&size=100)
 * 누르면 그 물건의 기록 화면(ItemActivity)
 */
public class ItemsFragment extends Fragment implements MainActivity.Reloadable {

    private static final int MAX_PAGES = 10;    // 하루 최대 1000건까지만 셈

    private final Tasks tasks = new Tasks();
    private Prefs prefs;
    private DeskGuardApi api;
    private TextView summary;
    private TextView empty;
    private SwipeRefreshLayout swipe;
    private LabelAdapter adapter;

    @Nullable
    @Override
    public View onCreateView(@NonNull LayoutInflater inflater, @Nullable ViewGroup container,
                             @Nullable Bundle savedInstanceState) {
        return inflater.inflate(R.layout.fragment_items, container, false);
    }

    @Override
    public void onViewCreated(@NonNull View view, @Nullable Bundle savedInstanceState) {
        prefs = new Prefs(requireContext());
        api = prefs.api();
        summary = view.findViewById(R.id.summary);
        empty = view.findViewById(R.id.empty);
        swipe = view.findViewById(R.id.swipe);
        adapter = new LabelAdapter(api, s -> startActivity(ItemActivity.intent(requireContext(), s.label, 0)));
        RecyclerView list = view.findViewById(R.id.list);
        list.setLayoutManager(new LinearLayoutManager(requireContext()));
        list.setAdapter(adapter);
        swipe.setColorSchemeResources(R.color.brand);
        swipe.setOnRefreshListener(this::reload);
        reload();
    }

    @Override
    public void onResume() {
        super.onResume();
        ((MainActivity) requireActivity()).setHeader(getString(R.string.header_items),
                getString(R.string.header_items_sub));
    }

    @Override
    public void onDestroyView() {
        tasks.cancelAll();
        super.onDestroyView();
    }

    @Override
    public void reload() {
        swipe.setRefreshing(true);
        int deviceId = prefs.deviceId();
        tasks.run(new BackgroundTask<List<EventItem>>() {
            @Override
            protected List<EventItem> doInBackground() throws Exception {
                Map<String, String> params = new LinkedHashMap<>();
                params.put("device", String.valueOf(deviceId));
                params.put("date", TimeText.today());
                params.put("size", "100");
                EventPage page = api.events(params);
                List<EventItem> all = new ArrayList<>(page.results);
                for (int i = 1; i < MAX_PAGES && page.next != null; i++) {
                    page = api.eventsPage(page.next);
                    all.addAll(page.results);
                }
                return all;
            }

            @Override
            protected void onPostExecute(List<EventItem> all) {
                swipe.setRefreshing(false);
                List<LabelSummary> groups = LabelSummary.group(all);
                adapter.submit(groups);
                summary.setText(getString(R.string.items_summary, groups.size(), all.size()));
                empty.setText(R.string.items_empty);
                empty.setVisibility(groups.isEmpty() ? View.VISIBLE : View.GONE);
            }

            @Override
            protected void onError(Exception e) {
                swipe.setRefreshing(false);
                if (Errors.unauthorized(e)) {
                    ((MainActivity) requireActivity()).onUnauthorized();
                    return;
                }
                empty.setText(Errors.message(requireContext(), e, prefs.server()));
                empty.setVisibility(View.VISIBLE);
            }
        });
    }
}
