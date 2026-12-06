package com.woojin.deskguard;

import android.graphics.Bitmap;
import android.os.Handler;
import android.os.Looper;
import android.util.LruCache;
import android.widget.ImageView;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * 목록 사진 비동기 로딩 + 메모리 캐시
 * 사진 주소는 토큰이 있어야 열려서(F3) 이미지 라이브러리 대신 DeskGuardApi.image() 로 받는다.
 * RecyclerView 가 뷰를 재사용하므로, 다 받았을 때 그 뷰가 아직 같은 주소를 보여주는지 확인하고 넣는다.
 */
public final class ImageLoader {

    private static final int CACHE_BYTES = (int) Math.min(Runtime.getRuntime().maxMemory() / 8, 32L * 1024 * 1024);
    private static final LruCache<String, Bitmap> CACHE = new LruCache<String, Bitmap>(CACHE_BYTES) {
        @Override
        protected int sizeOf(String key, Bitmap value) {
            return value.getByteCount();
        }
    };
    private static final ExecutorService POOL = Executors.newFixedThreadPool(4);
    private static final Handler MAIN = new Handler(Looper.getMainLooper());

    private ImageLoader() {
    }

    public static void load(ImageView view, String url, int maxWidth, DeskGuardApi api) {
        String key = url + "@" + maxWidth;
        view.setTag(R.id.tag_image_url, key);
        Bitmap cached = url == null ? null : CACHE.get(key);
        if (cached != null) {
            view.setImageBitmap(cached);
            return;
        }
        view.setImageResource(R.drawable.ic_image_placeholder);
        if (url == null || url.isEmpty()) return;
        POOL.submit(() -> {
            Bitmap bitmap = loadSync(url, maxWidth, api);
            MAIN.post(() -> {
                if (bitmap != null && key.equals(view.getTag(R.id.tag_image_url))) view.setImageBitmap(bitmap);
            });
        });
    }

    /** 백그라운드에서 바로 받기 (알림 큰 사진용) */
    public static Bitmap loadSync(String url, int maxWidth, DeskGuardApi api) {
        String key = url + "@" + maxWidth;
        Bitmap cached = CACHE.get(key);
        if (cached != null) return cached;
        try {
            Bitmap bitmap = api.image(url, maxWidth);
            if (bitmap != null) CACHE.put(key, bitmap);
            return bitmap;
        } catch (Exception e) {
            return null;
        }
    }

    public static void clear() {
        CACHE.evictAll();
    }
}
