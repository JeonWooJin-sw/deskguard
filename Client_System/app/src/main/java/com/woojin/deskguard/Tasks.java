package com.woojin.deskguard;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

/** 화면이 닫히면 진행 중인 백그라운드 작업을 같이 취소 (닫힌 화면의 뷰를 건드리지 않게) */
public final class Tasks {

    private final List<BackgroundTask<?>> tasks = new ArrayList<>();

    public void run(BackgroundTask<?> task) {
        Iterator<BackgroundTask<?>> it = tasks.iterator();
        while (it.hasNext()) {
            if (it.next().isFinished()) it.remove();
        }
        tasks.add(task);
        task.execute();
    }

    public void cancelAll() {
        for (BackgroundTask<?> task : tasks) task.cancel();
        tasks.clear();
    }
}
