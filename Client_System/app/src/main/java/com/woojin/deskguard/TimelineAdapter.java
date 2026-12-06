package com.woojin.deskguard;

import android.content.Context;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.ForegroundColorSpan;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.TextView;

import androidx.annotation.NonNull;
import androidx.core.content.ContextCompat;
import androidx.recyclerview.widget.RecyclerView;

import java.util.ArrayList;
import java.util.List;

/** 타임라인 목록 : 날짜 줄 + 감지 기록 + 맨 아래 안내 줄 */
public class TimelineAdapter extends RecyclerView.Adapter<RecyclerView.ViewHolder> {

    public interface OnClick {
        void onClick(EventItem event);
    }

    static final int TYPE_DAY = 0;
    static final int TYPE_EVENT = 1;
    static final int TYPE_FOOTER = 2;

    private final DeskGuardApi api;
    private final OnClick onClick;
    private final List<EventItem> events = new ArrayList<>();
    private List<Object> rows = new ArrayList<>();
    private String footer = "";

    public TimelineAdapter(DeskGuardApi api, OnClick onClick) {
        this.api = api;
        this.onClick = onClick;
    }

    /** 처음 20개 (조건을 바꾸면 새로) */
    public void set(List<EventItem> list, String footer) {
        events.clear();
        events.addAll(list);
        this.footer = footer;
        rows = DayRows.build(events);
        notifyDataSetChanged();
    }

    /** 아래로 내려서 받은 다음 20개 */
    public void add(List<EventItem> list, String footer) {
        events.addAll(list);
        this.footer = footer;
        rows = DayRows.build(events);
        notifyDataSetChanged();
    }

    public void setFooter(String footer) {
        this.footer = footer;
        notifyDataSetChanged();
    }

    @Override
    public int getItemCount() {
        return rows.size() + (footer.isEmpty() ? 0 : 1);
    }

    @Override
    public int getItemViewType(int position) {
        if (position >= rows.size()) return TYPE_FOOTER;
        return rows.get(position) instanceof EventItem ? TYPE_EVENT : TYPE_DAY;
    }

    static class TextHolder extends RecyclerView.ViewHolder {
        TextHolder(View view) {
            super(view);
        }
    }

    static class EventHolder extends RecyclerView.ViewHolder {
        final ImageView thumb;
        final TextView title;
        final TextView meta;
        final TextView badge;

        EventHolder(View view) {
            super(view);
            thumb = view.findViewById(R.id.thumb);
            title = view.findViewById(R.id.title);
            meta = view.findViewById(R.id.meta);
            badge = view.findViewById(R.id.badge);
        }
    }

    @NonNull
    @Override
    public RecyclerView.ViewHolder onCreateViewHolder(@NonNull ViewGroup parent, int viewType) {
        LayoutInflater inflater = LayoutInflater.from(parent.getContext());
        if (viewType == TYPE_EVENT) return new EventHolder(inflater.inflate(R.layout.item_event, parent, false));
        int layout = viewType == TYPE_DAY ? R.layout.item_day : R.layout.item_footer;
        return new TextHolder(inflater.inflate(layout, parent, false));
    }

    @Override
    public void onBindViewHolder(@NonNull RecyclerView.ViewHolder holder, int position) {
        int type = getItemViewType(position);
        if (type == TYPE_FOOTER) {
            ((TextView) holder.itemView).setText(footer);
        } else if (type == TYPE_DAY) {
            ((TextView) holder.itemView).setText((String) rows.get(position));
        } else {
            bindEvent((EventHolder) holder, (EventItem) rows.get(position));
        }
    }

    private void bindEvent(EventHolder h, EventItem e) {
        Context c = h.itemView.getContext();
        // ▼ 사라짐(빨강) / ▲ 나타남(초록), 외출 중 나타난 사람은 빨강
        boolean bad = e.isGone() || e.isPerson();
        SpannableStringBuilder title = new SpannableStringBuilder(e.isGone() ? "▼ " : "▲ ");
        title.setSpan(new ForegroundColorSpan(ContextCompat.getColor(c, bad ? R.color.bad : R.color.ok)),
                0, 1, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        title.append(e.shortTitle());
        h.title.setText(title);
        h.meta.setText(c.getString(e.isAlert ? R.string.meta_mode : R.string.meta_log,
                TimeText.time(e.created), e.modeKo()));
        if (e.isAlert) {
            h.badge.setVisibility(View.VISIBLE);
            h.badge.setText(e.checked ? R.string.badge_checked : R.string.badge_alert);
            h.badge.setTextColor(ContextCompat.getColor(c, e.checked ? R.color.muted : R.color.bad));
            h.badge.setBackgroundResource(e.checked ? R.drawable.bg_chip_muted : R.drawable.bg_chip_bad);
        } else {
            h.badge.setVisibility(View.GONE);
        }
        ImageLoader.load(h.thumb, e.thumbnailUrl, 320, api);
        h.itemView.setOnClickListener(v -> onClick.onClick(e));
    }
}
