package com.woojin.deskguard;

import android.content.Context;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Typeface;
import android.os.Bundle;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.StyleSpan;
import android.view.View;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import androidx.appcompat.app.AppCompatActivity;
import androidx.core.app.NotificationManagerCompat;

import com.google.android.material.appbar.MaterialToolbar;

import java.util.Locale;

/**
 * 경보·감지 기록 상세 (GET /api_root/events/{id}/ + 사진 /events/{id}/image/)
 * F1 : 외출 모드 경보면 '확인했어요'로 확인 처리 (PATCH /api_root/events/{id}/ {"checked": true})
 */
public class AlertActivity extends AppCompatActivity {

    public static final String EXTRA_EVENT_ID = "event_id";

    public static Intent intent(Context context, int eventId) {
        return new Intent(context, AlertActivity.class).putExtra(EXTRA_EVENT_ID, eventId);
    }

    private static class Loaded {
        final EventItem event;
        final Bitmap photo;

        Loaded(EventItem event, Bitmap photo) {
            this.event = event;
            this.photo = photo;
        }
    }

    private final Tasks tasks = new Tasks();
    private Prefs prefs;
    private DeskGuardApi api;
    private int eventId;
    private MaterialToolbar toolbar;
    private View content;
    private ProgressBar progress;
    private ImageView photo;
    private TextView tag;
    private TextView valueItem;
    private TextView valueSeen;
    private TextView valueConfirmed;
    private TextView valueDetected;
    private TextView valueMode;
    private TextView valuePosition;
    private TextView valueChecked;
    private Button check;
    private Button history;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        eventId = getIntent().getIntExtra(EXTRA_EVENT_ID, -1);
        prefs = new Prefs(this);
        if (eventId < 0 || !prefs.loggedIn()) {
            finish();
            return;
        }
        api = prefs.api();
        Screens.edgeToEdge(this);
        setContentView(R.layout.activity_alert);
        toolbar = findViewById(R.id.toolbar);
        Screens.applyInsets(findViewById(R.id.main), toolbar, true);
        toolbar.setNavigationOnClickListener(v -> finish());
        toolbar.setTitle(R.string.alert_title);

        content = findViewById(R.id.content);
        progress = findViewById(R.id.progress);
        photo = findViewById(R.id.photo);
        tag = findViewById(R.id.tag);
        valueItem = findViewById(R.id.value_item);
        valueSeen = findViewById(R.id.value_seen);
        valueConfirmed = findViewById(R.id.value_confirmed);
        valueDetected = findViewById(R.id.value_detected);
        valueMode = findViewById(R.id.value_mode);
        valuePosition = findViewById(R.id.value_position);
        valueChecked = findViewById(R.id.value_checked);
        check = findViewById(R.id.check);
        history = findViewById(R.id.history);
        check.setOnClickListener(v -> markChecked());
        load();
    }

    @Override
    protected void onDestroy() {
        tasks.cancelAll();
        super.onDestroy();
    }

    private void load() {
        int width = getResources().getDisplayMetrics().widthPixels;
        tasks.run(new BackgroundTask<Loaded>() {
            @Override
            protected Loaded doInBackground() throws Exception {
                EventItem event = api.event(eventId);
                return new Loaded(event, api.image(event.imageUrl, width));
            }

            @Override
            protected void onPostExecute(Loaded loaded) {
                progress.setVisibility(View.GONE);
                content.setVisibility(View.VISIBLE);
                if (loaded.photo != null) photo.setImageBitmap(loaded.photo);
                else photo.setImageResource(R.drawable.ic_image_placeholder);
                show(loaded.event);
            }

            @Override
            protected void onError(Exception e) {
                progress.setVisibility(View.GONE);
                toolbar.setSubtitle(Errors.message(AlertActivity.this, e, prefs.server()));
            }
        });
    }

    private void show(EventItem e) {
        toolbar.setTitle(e.isAlert ? R.string.alert_title : R.string.event_title);
        toolbar.setSubtitle(e.title);                   // 엣지가 붙인 제목 (예: cell phone #2 사라짐 (0399))

        tag.setText(e.kindKo());
        tag.setBackgroundResource(e.isGone() || e.isPerson() ? R.drawable.bg_tag_bad : R.drawable.bg_tag_ok);

        SpannableStringBuilder item = new SpannableStringBuilder(Labels.ko(e.label));
        item.setSpan(new StyleSpan(Typeface.BOLD), 0, item.length(), Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        item.append(" (").append(e.label).append(" #").append(String.valueOf(e.trackId)).append(')');
        valueItem.setText(item);

        if (e.isGone()) {
            // 사라짐 : 마지막으로 보인 시각과, 사라졌다고 판단한 시각 (그 사이가 엣지의 판단 시간)
            findViewById(R.id.row_seen).setVisibility(e.seenAt.isEmpty() ? View.GONE : View.VISIBLE);
            valueSeen.setText(TimeText.shortStamp(e.seenAt));
            findViewById(R.id.row_confirmed).setVisibility(View.VISIBLE);
            double seconds = TimeText.secondsBetween(e.seenAt, e.created);
            valueConfirmed.setText(seconds >= 0
                    ? getString(R.string.alert_gone_after, TimeText.shortStamp(e.created),
                    String.format(Locale.US, "%.1f", seconds))
                    : TimeText.shortStamp(e.created));
            findViewById(R.id.row_detected).setVisibility(View.GONE);
        } else {
            findViewById(R.id.row_seen).setVisibility(View.GONE);
            findViewById(R.id.row_confirmed).setVisibility(View.GONE);
            findViewById(R.id.row_detected).setVisibility(View.VISIBLE);
            valueDetected.setText(TimeText.shortStamp(e.created));
        }
        findViewById(R.id.row_position).setVisibility(e.position.isEmpty() ? View.GONE : View.VISIBLE);
        valuePosition.setText(getString(R.string.alert_position_value, e.position));
        valueMode.setText(getString(e.isAlert ? R.string.alert_mode_alert : R.string.alert_mode_log, e.modeKo()));
        showChecked(e);
        history.setOnClickListener(v -> startActivity(ItemActivity.intent(this, e.label, e.trackId)));
    }

    /** 확인 여부 줄과 '확인했어요' 버튼 (주인 계정만 누를 수 있음) */
    private void showChecked(EventItem e) {
        findViewById(R.id.row_checked).setVisibility(e.isAlert && e.checked ? View.VISIBLE : View.GONE);
        valueChecked.setText(getString(R.string.alert_checked, TimeText.shortStamp(e.checkedAt)));
        check.setVisibility(e.isAlert && !e.checked && prefs.isOwner() ? View.VISIBLE : View.GONE);
    }

    private void markChecked() {
        check.setEnabled(false);
        tasks.run(new BackgroundTask<EventItem>() {
            @Override
            protected EventItem doInBackground() throws Exception {
                return api.setChecked(eventId, true);
            }

            @Override
            protected void onPostExecute(EventItem updated) {
                check.setEnabled(true);
                NotificationManagerCompat.from(AlertActivity.this).cancel(Notifications.alertId(eventId));
                Toast.makeText(AlertActivity.this, R.string.alert_check_done, Toast.LENGTH_SHORT).show();
                showChecked(updated);
            }

            @Override
            protected void onError(Exception e) {
                check.setEnabled(true);
                Toast.makeText(AlertActivity.this, Errors.message(AlertActivity.this, e, prefs.server()),
                        Toast.LENGTH_LONG).show();
            }
        });
    }
}
