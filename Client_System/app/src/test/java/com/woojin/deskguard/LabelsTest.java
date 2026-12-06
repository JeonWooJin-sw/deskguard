package com.woojin.deskguard;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;

public class LabelsTest {

    @Test
    public void cocoHas80Names() {
        assertEquals(80, Labels.COCO.length);
        assertEquals(80, Labels.KOREAN.length);
        assertEquals(80, new HashSet<>(Arrays.asList(Labels.COCO)).size());
    }

    @Test
    public void koreanNames() {
        assertEquals("휴대폰", Labels.ko("cell phone"));
        assertEquals("컵", Labels.ko("cup"));
        assertEquals("사람", Labels.ko("person"));
        assertEquals("wallet", Labels.ko("wallet"));        // 모르는 이름은 그대로
        assertEquals("책 #3", Labels.name("book", 3));
    }

    @Test
    public void settingsOrder_deskItemsFirstWithoutPerson() {
        List<String> order = Labels.settingsOrder();
        assertEquals(79, order.size());
        assertFalse(order.contains("person"));
        assertEquals(Labels.DESK_ITEMS, order.subList(0, Labels.DESK_ITEMS.size()));
    }

    @Test
    public void settingsVisible() {
        List<String> collapsed = Labels.settingsVisible(Collections.singletonList("scissors"), false);
        assertEquals(11, collapsed.size());                 // 자주 쓰는 10종 + 감시 중인 가위
        assertTrue(collapsed.contains("scissors"));
        assertFalse(collapsed.contains("toaster"));
        assertEquals(79, Labels.settingsVisible(Collections.emptyList(), true).size());
    }
}
