package com.woojin.deskguard;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertTrue;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;

public class DeviceTest {

    private static JSONObject json(boolean owner) throws Exception {
        return new JSONObject()
                .put("id", 3).put("name", "desk-0399").put("owner", "woojin0399").put("is_owner", owner)
                .put("mode", "away").put("mode_changed", "2026-12-06T14:05:00+09:00")
                .put("watch_labels", new JSONArray(Arrays.asList("cup", "cell phone", "book")))
                .put("blur_person", true).put("online", true).put("last_seen", JSONObject.NULL);
    }

    @Test
    public void fromJson() throws Exception {
        Device d = Device.fromJson(json(true));
        assertEquals(3, d.id);
        assertTrue(d.isOwner);
        assertTrue(d.isAway());
        assertEquals("2026-12-06T14:05:00+09:00", d.modeChanged);
        assertEquals("", d.lastSeen);
        assertEquals(Arrays.asList("cup", "cell phone", "book"), d.watchLabels);
    }

    @Test
    public void missingModeChanged() throws Exception {
        JSONObject j = json(false);
        j.remove("mode_changed");
        assertEquals("", Device.fromJson(j).modeChanged);
    }

    @Test
    public void watchSummary_usesSettingsOrder() throws Exception {
        // 설정 화면 순서 (휴대폰, 노트북, 책, 컵 ...) 로 보여줌
        assertEquals("휴대폰 · 책 · 컵", Device.fromJson(json(true)).watchSummary());
    }

    @Test
    public void pick_prefersOwnDevice() throws Exception {
        Device shared = Device.fromJson(json(false));
        Device own = Device.fromJson(json(true));
        assertSame(own, Device.pick(Arrays.asList(shared, own)));
        assertSame(shared, Device.pick(Collections.singletonList(shared)));    // 조회용 계정
        assertNull(Device.pick(new ArrayList<>()));
        assertFalse(shared.isOwner);
    }
}
