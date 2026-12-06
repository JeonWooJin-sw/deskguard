package com.woojin.deskguard;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

public class NetTest {

    @Test
    public void localAddresses() {
        assertTrue(Net.isLocalAddress("http://10.0.2.2:8000"));
        assertTrue(Net.isLocalAddress("http://192.168.0.12:8000/"));
        assertTrue(Net.isLocalAddress("http://172.20.1.5:8000"));
        assertTrue(Net.isLocalAddress("http://localhost:8000"));
        assertTrue(Net.isLocalAddress("http://127.0.0.1:8000"));
        assertFalse(Net.isLocalAddress("http://172.32.0.1"));
        assertFalse(Net.isLocalAddress(Prefs.CLOUD_SERVER));
        assertFalse(Net.isLocalAddress("잘못된 주소"));
        assertFalse(Net.isLocalAddress(null));
    }

    @Test
    public void hostAndAuthority() {
        assertEquals("10.0.2.2", Net.host("http://10.0.2.2:8000"));
        assertEquals("10.0.2.2:8000", Net.authority("http://10.0.2.2:8000"));
        assertEquals("woojin123123.pythonanywhere.com", Net.authority(Prefs.CLOUD_SERVER));
    }
}
