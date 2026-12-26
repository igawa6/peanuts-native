package dev.peanuts.app;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.AlertDialog;
import android.content.Context;
import android.os.Debug;
import android.os.Process;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.Locale;

/**
 * Read-only memory diagnostics for the launcher process and Android. Ordinary apps cannot
 * reclaim memory owned by other processes or safely clear the system page cache.
 */
final class MemoryManagement {
    private MemoryManagement() {}

    static void show(Activity activity) {
        ActivityManager manager = (ActivityManager) activity.getSystemService(Context.ACTIVITY_SERVICE);
        TextView system = line(activity);
        TextView app = line(activity);
        TextView heap = line(activity);
        TextView limits = line(activity);
        TextView advice = line(activity);
        advice.setTextSize(12);

        LinearLayout body = new LinearLayout(activity);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(activity, 18), dp(activity, 10), dp(activity, 18), dp(activity, 8));
        body.addView(system);
        body.addView(app);
        body.addView(heap);
        body.addView(limits);
        body.addView(advice);

        Button refresh = new Button(activity);
        refresh.setText("Refresh");
        body.addView(refresh);

        AlertDialog dialog = new dev.peanuts.ui.Sheet(activity).setTitle("Memory Management")
                .setView(body).setPositiveButton("Close", null).create();
        Runnable update = () -> {
            if (activity.isFinishing()) return;
            ActivityManager.MemoryInfo info = new ActivityManager.MemoryInfo();
            if (manager != null) manager.getMemoryInfo(info);
            long total = info.totalMem;
            long available = info.availMem;
            long used = Math.max(0, total - available);
            system.setText("System RAM: " + mb(used) + " used / " + mb(total)
                    + " total (" + (total > 0 ? Math.round(used * 100d / total) : 0) + "%)");
            if (manager != null) {
                Debug.MemoryInfo detail = new Debug.MemoryInfo();
                Debug.getMemoryInfo(detail);
                app.setText("Peanuts Native: " + mb(detail.getTotalPss() * 1024L) + " PSS");
                Runtime runtime = Runtime.getRuntime();
                heap.setText("App heap: " + mb(runtime.totalMemory() - runtime.freeMemory())
                        + " used / " + mb(runtime.maxMemory()) + " max");
                limits.setText("Android memory class: " + manager.getMemoryClass() + " MB"
                        + (manager.isLowRamDevice() ? " · low-RAM device" : " · standard device")
                        + "\nLow-memory state: " + (info.lowMemory ? "Yes" : "No")
                        + " · Android low-memory threshold: " + mb(info.threshold));
            } else {
                app.setText("App memory: unavailable");
                heap.setText("App heap: unavailable");
                limits.setText("Memory limits: unavailable");
            }
            advice.setText("Read-only monitor. Android manages RAM and may reclaim cached processes automatically. "
                    + "This app cannot safely free RAM belonging to other apps; force-stopping apps or clearing shader/game caches can cause problems.");
        };
        refresh.setOnClickListener(v -> update.run());
        dialog.show();
        update.run();
    }

    private static TextView line(Context context) {
        TextView view = new TextView(context);
        view.setTextSize(14);
        view.setPadding(0, dp(context, 6), 0, dp(context, 6));
        return view;
    }

    private static String mb(long bytes) {
        return String.format(Locale.ROOT, "%.0f MB", bytes / (1024d * 1024d));
    }

    private static int dp(Context context, int value) {
        return (int) (value * context.getResources().getDisplayMetrics().density + 0.5f);
    }
}
