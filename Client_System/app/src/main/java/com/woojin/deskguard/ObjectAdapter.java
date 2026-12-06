package com.woojin.deskguard;

import android.content.Context;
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

/** 홈 화면의 책상 위 물건 목록 (사진 · 이름 · 있음/사라짐) */
public class ObjectAdapter extends RecyclerView.Adapter<ObjectAdapter.Holder> {

    public interface OnClick {
        void onClick(DeviceStatus.ObjectState object);
    }

    private final List<DeviceStatus.ObjectState> items = new ArrayList<>();
    private final DeskGuardApi api;
    private final OnClick onClick;

    public ObjectAdapter(DeskGuardApi api, OnClick onClick) {
        this.api = api;
        this.onClick = onClick;
    }

    public void submit(List<DeviceStatus.ObjectState> objects) {
        items.clear();
        items.addAll(objects);
        notifyDataSetChanged();
    }

    static class Holder extends RecyclerView.ViewHolder {
        final ImageView thumb;
        final TextView name;
        final TextView label;
        final TextView state;

        Holder(View view) {
            super(view);
            thumb = view.findViewById(R.id.thumb);
            name = view.findViewById(R.id.name);
            label = view.findViewById(R.id.label);
            state = view.findViewById(R.id.state);
        }
    }

    @NonNull
    @Override
    public Holder onCreateViewHolder(@NonNull ViewGroup parent, int viewType) {
        return new Holder(LayoutInflater.from(parent.getContext()).inflate(R.layout.item_object, parent, false));
    }

    @Override
    public void onBindViewHolder(@NonNull Holder h, int position) {
        DeviceStatus.ObjectState o = items.get(position);
        Context c = h.itemView.getContext();
        h.name.setText(Labels.ko(o.label));
        h.label.setText(c.getString(R.string.item_sub_track, o.label, o.trackId));
        if (o.present) {
            h.state.setText(c.getString(R.string.state_present, TimeText.hm(o.since)));
            h.state.setTextColor(ContextCompat.getColor(c, R.color.ok));
            h.state.setBackgroundResource(R.drawable.bg_chip_ok);
        } else {
            h.state.setText(c.getString(R.string.state_gone, TimeText.hm(o.since)));
            h.state.setTextColor(ContextCompat.getColor(c, R.color.bad));
            h.state.setBackgroundResource(R.drawable.bg_chip_bad);
        }
        // 사라진 물건은 마지막으로 보인 장면(박스 표시)이 썸네일
        ImageLoader.load(h.thumb, o.thumbnailUrl, 320, api);
        h.itemView.setOnClickListener(v -> onClick.onClick(o));
    }

    @Override
    public int getItemCount() {
        return items.size();
    }
}
