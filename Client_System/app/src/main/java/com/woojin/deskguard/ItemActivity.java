package com.woojin.deskguard;

import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.os.Bundle;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.AbsoluteSizeSpan;
import android.text.style.ForegroundColorSpan;
import android.view.LayoutInflater;
import android.view.View;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import androidx.appcompat.app.AppCompatActivity;
import androidx.core.content.ContextCompat;

import com.google.android.material.appbar.MaterialToolbar;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 물건별 기록 : 한 물건(또는 한 종류)의 마지막 모습, 오늘 횟수, 나타남·사라짐 기록
 * GET /api_root/events/?device=&label=cell phone&track=2   (20개씩)
 */
public class ItemActivity extends AppCompatActivity {

    static final String EXTRA_LABEL = "label";
    static final String EXTRA_TRACK = "track";

    public static Intent intent(Context context, String label, int track) {
        return new Intent(context, ItemActivity.class).putExtra(EXTRA_LABEL, label).putExtra(EXTRA_TRACK, track);
    }

    /** 처음 불러올 때 받는 것 */
    private static class First {
        EventPage page;
        int appear;
        int gone;
        int alerts;
        Bitmap photo;
    }

    private final Tasks tasks = new Tasks();
    private Prefs prefs;
    private DeskGuardApi api;
    private String label;
    private int track;
    private ImageView photo;
    private TextView caption;
    private TextView statAppear;
    private TextView statGone;
    private TextView statAlert;
    private TextView empty;
    private LinearLayout history;
    private Button more;
    private ProgressBar progress;
    private String nextUrl;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        label = getIntent().getStringExtra(EXTRA_LABEL);
        track = getIntent().getIntExtra(EXTRA_TRACK, 0);
        if (label == null) {
            finish();
            return;
        }
        Screens.edgeToEdge(this);
        setContentView(R.layout.activity_item);
        MaterialToolbar toolbar = findViewById(R.id.toolbar);
        Screens.applyInsets(findViewById(R.id.main), toolbar, true);
        toolbar.setNavigationOnClickListener(v -> finish());
        toolbar.setTitle(getString(R.string.item_title, Labels.ko(label)));
        toolbar.setSubtitle(track > 0 ? getString(R.string.item_sub_track, label, track)
                : getString(R.string.item_sub_all, label));

        prefs = new Prefs(this);
        api = prefs.api();
        photo = findViewById(R.id.photo);
        caption = findViewById(R.id.caption);
        statAppear = findViewById(R.id.stat_appear);
        statGone = findViewById(R.id.stat_gone);
        statAlert = findViewById(R.id.stat_alert);
        empty = findViewById(R.id.empty);
        history = findViewById(R.id.history);
        more = findViewById(R.id.more);
        progress = findViewById(R.id.progress);
        more.setOnClickListener(v -> loadMore());
        load();
    }

    @Override
    protected void onDestroy() {
        tasks.cancelAll();
        super.onDestroy();
    }

    /** 이 물건 조건 (기기 + 종류 + 번호) */
    private Map<String, String> base() {
        Map<String, String> params = new LinkedHashMap<>();
        params.put("device", String.valueOf(prefs.deviceId()));
        params.put("label", label);
        if (track > 0) params.put("track", String.valueOf(track));
        return params;
    }

    /** 오늘 조건에 맞는 개수만 (size=1 로 받고 count 사용) */
    private int countToday(String key, String value) throws Exception {
        Map<String, String> params = base();
        params.put("date", TimeText.today());
        params.put(key, value);
        params.put("size", "1");
        return api.events(params).count;
    }

    private void load() {
        int width = getResources().getDisplayMetrics().widthPixels;
        tasks.run(new BackgroundTask<First>() {
            @Override
            protected First doInBackground() throws Exception {
                First first = new First();
                first.page = api.events(base());
                first.appear = countToday("kind", EventItem.APPEAR);
                first.gone = countToday("kind", EventItem.DISAPPEAR);
                first.alerts = countToday("alert", "1");
                if (!first.page.results.isEmpty()) {
                    first.photo = api.image(first.page.results.get(0).imageUrl, width);
                }
                return first;
            }

            @Override
            protected void onPostExecute(First first) {
                progress.setVisibility(View.GONE);
                statAppear.setText(String.valueOf(first.appear));
                statGone.setText(String.valueOf(first.gone));
                statAlert.setText(String.valueOf(first.alerts));
                List<EventItem> events = first.page.results;
                if (events.isEmpty()) {
                    photo.setVisibility(View.GONE);
                    caption.setVisibility(View.GONE);
                    empty.setVisibility(View.VISIBLE);
                } else {
                    // 가장 최근 기록의 사진 (사라짐이면 마지막으로 보인 장면)
                    EventItem latest = events.get(0);
                    if (first.photo != null) photo.setImageBitmap(first.photo);
                    else photo.setImageResource(R.drawable.ic_image_placeholder);
                    photo.setOnClickListener(v -> startActivity(AlertActivity.intent(ItemActivity.this, latest.id)));
                    String text = latest.isGone() && !latest.seenAt.isEmpty()
                            ? getString(R.string.item_photo_last, TimeText.shortStamp(latest.seenAt))
                            : getString(R.string.item_photo_recent, TimeText.shortStamp(latest.created));
                    if (!latest.position.isEmpty()) text += getString(R.string.item_photo_position, latest.position);
                    caption.setText(text);
                }
                addRows(events);
                nextUrl = first.page.next;
                more.setVisibility(nextUrl != null ? View.VISIBLE : View.GONE);
            }

            @Override
            protected void onError(Exception e) {
                progress.setVisibility(View.GONE);
                empty.setText(Errors.message(ItemActivity.this, e, prefs.server()));
                empty.setVisibility(View.VISIBLE);
            }
        });
    }

    private void loadMore() {
        if (nextUrl == null) return;
        String url = nextUrl;
        more.setEnabled(false);
        tasks.run(new BackgroundTask<EventPage>() {
            @Override
            protected EventPage doInBackground() throws Exception {
                return api.eventsPage(url);
            }

            @Override
            protected void onPostExecute(EventPage page) {
                more.setEnabled(true);
                addRows(page.results);
                nextUrl = page.next;
                more.setVisibility(nextUrl != null ? View.VISIBLE : View.GONE);
            }

            @Override
            protected void onError(Exception e) {
                more.setEnabled(true);
                Toast.makeText(ItemActivity.this, Errors.message(ItemActivity.this, e, prefs.server()),
                        Toast.LENGTH_SHORT).show();
            }
        });
    }

    /** "14:32  ●  사라짐 (외출 · 경보)" 줄 */
    private void addRows(List<EventItem> events) {
        LayoutInflater inflater = getLayoutInflater();
        for (EventItem e : events) {
            View row = inflater.inflate(R.layout.item_history, history, false);
            ((TextView) row.findViewById(R.id.time)).setText(timeText(e));
            row.findViewById(R.id.dot).setBackgroundResource(
                    e.isGone() || e.isAlert ? R.drawable.bg_dot_bad : R.drawable.bg_dot_ok);
            ((TextView) row.findViewById(R.id.text)).setText(e.historyText(track == 0));
            row.setOnClickListener(v -> startActivity(AlertActivity.intent(this, e.id)));
            history.addView(row);
        }
    }

    /** 오늘이면 "14:32", 다른 날이면 아래에 작게 날짜 */
    private CharSequence timeText(EventItem e) {
        SpannableStringBuilder text = new SpannableStringBuilder(TimeText.hm(e.created));
        String day = TimeText.day(e.created);
        if (!day.equals(TimeText.today())) {
            int start = text.length();
            text.append("\n").append(day.substring(5));
            text.setSpan(new AbsoluteSizeSpan(12, true), start, text.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            text.setSpan(new ForegroundColorSpan(ContextCompat.getColor(this, R.color.muted)), start, text.length(),
                    Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        }
        return text;
    }
}
