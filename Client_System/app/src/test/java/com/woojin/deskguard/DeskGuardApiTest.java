package com.woojin.deskguard;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import org.junit.Test;

import java.util.LinkedHashMap;
import java.util.Map;

public class DeskGuardApiTest {

    @Test
    public void query_encodesAndSkipsEmpty() throws Exception {
        Map<String, String> params = new LinkedHashMap<>();
        params.put("device", "1");
        params.put("label", "cell phone");
        params.put("date", "");
        params.put("kind", null);
        params.put("alert", "1");
        assertEquals("device=1&label=cell+phone&alert=1", DeskGuardApi.query(params));
    }

    @Test
    public void trimSlash() {
        assertEquals("http://10.0.2.2:8000", DeskGuardApi.trimSlash(" http://10.0.2.2:8000/ "));
        assertEquals("https://a.com", DeskGuardApi.trimSlash("https://a.com"));
    }

    @Test
    public void sameServer_keepsTokenOnHttps() {
        DeskGuardApi api = new DeskGuardApi("https://woojin123123.pythonanywhere.com", "t");
        // 프록시 뒤 서버가 http 로 알려 줘도 https 로 맞춤
        assertEquals("https://woojin123123.pythonanywhere.com/api_root/events/3/image/",
                api.sameServer("http://woojin123123.pythonanywhere.com/api_root/events/3/image/"));
        assertEquals("https://woojin123123.pythonanywhere.com/api_root/events/?page=2&device=1",
                api.sameServer("http://woojin123123.pythonanywhere.com/api_root/events/?page=2&device=1"));
        assertEquals("https://woojin123123.pythonanywhere.com/api_root/events/1/image/",
                api.sameServer("/api_root/events/1/image/"));
        assertEquals("https://other.com/x.jpg", api.sameServer("https://other.com/x.jpg"));   // 다른 서버는 그대로
    }

    @Test
    public void tokenOnlyForOurServer() {
        DeskGuardApi api = new DeskGuardApi("http://10.0.2.2:8000", "t");
        assertTrue(api.isOurServer("http://10.0.2.2:8000/api_root/events/1/image/"));
        assertFalse(api.isOurServer("https://other.com/x.jpg"));
        assertFalse(api.isOurServer("not a url"));
        assertEquals("http://10.0.2.2:8000", api.origin());
    }

    @Test
    public void sampleSize_keepsWidthAtLeastRequested() {
        assertEquals(1, DeskGuardApi.sampleSize(960, 1080));
        assertEquals(1, DeskGuardApi.sampleSize(960, 600));
        assertEquals(2, DeskGuardApi.sampleSize(960, 320));
        assertEquals(4, DeskGuardApi.sampleSize(1920, 320));
        assertEquals(1, DeskGuardApi.sampleSize(1920, 0));
    }
}
