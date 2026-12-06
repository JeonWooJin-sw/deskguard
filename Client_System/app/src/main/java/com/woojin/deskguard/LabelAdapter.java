package com.woojin.deskguard;

import android.content.Context;
import android.view.LayoutInflater;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.TextView;

import androidx.annotation.NonNull;
import androidx.recyclerview.widget.RecyclerView;

import java.util.ArrayList;
import java.util.List;

/** 물건 탭 목록 (종류별 오늘 횟수) */
public class LabelAdapter extends RecyclerView.Adapter<LabelAdapter.Holder> {

    public interface OnClick {
        void onClick(LabelSummary summary);
    }

    private final List<LabelSummary> items = new ArrayList<>();
    private final DeskGuardApi api;
    private final OnClick onClick;

    public LabelAdapter(DeskGuardApi api, OnClick onClick) {
        this.api = api;
        this.onClick = onClick;
    }

    public void submit(List<LabelSummary> list) {
        items.clear();
        items.addAll(list);
        notifyDataSetChanged();
    }

    static class Holder extends RecyclerView.ViewHolder {
        final ImageView thumb;
        final TextView name;
        final TextView label;
        final TextView counts;
        final TextView time;

        Holder(View view) {
            super(view);
            thumb = view.findViewById(R.id.thumb);
            name = view.findViewById(R.id.name);
            label = view.findViewById(R.id.label);
            counts = view.findViewById(R.id.counts);
            time = view.findViewById(R.id.time);
        }
    }

    @NonNull
    @Override
    public Holder onCreateViewHolder(@NonNull ViewGroup parent, int viewType) {
        return new Holder(LayoutInflater.from(parent.getContext()).inflate(R.layout.item_label, parent, false));
    }

    @Override
    public void onBindViewHolder(@NonNull Holder h, int position) {
        LabelSummary s = items.get(position);
        Context c = h.itemView.getContext();
        h.name.setText(Labels.ko(s.label));
        h.label.setText(s.label);
        h.counts.setText(c.getString(R.string.item_counts, s.appear, s.gone, s.alerts));
        h.time.setText(TimeText.hm(s.latest.created));
        ImageLoader.load(h.thumb, s.latest.thumbnailUrl, 320, api);
        h.itemView.setOnClickListener(v -> onClick.onClick(s));
    }

    @Override
    public int getItemCount() {
        return items.size();
    }
}
