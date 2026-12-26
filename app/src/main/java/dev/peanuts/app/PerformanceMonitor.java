package dev.peanuts.app;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.Context;
import android.os.Build;
import android.os.Debug;
import android.os.PowerManager;

/** Read-only device and process diagnostics. No privileged frequency or governor controls are implied. */
final class PerformanceMonitor {
    private PerformanceMonitor() {}

    static void show(Activity activity) {
        ActivityManager am = (ActivityManager) activity.getSystemService(Context.ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo memory = new ActivityManager.MemoryInfo();
        if (am != null) am.getMemoryInfo(memory);

        Debug.MemoryInfo process = new Debug.MemoryInfo();
        Debug.getMemoryInfo(process);
        long total = memory.totalMem;
        long available = memory.availMem;
        long used = Math.max(0L, total - available);
        int percent = total > 0 ? (int) Math.min(100L, used * 100L / total) : 0;

        String thermal = thermalLabel(activity);
        String message = "Device RAM used: " + mb(used) + " / " + mb(total) + " (" + percent + "%)"
                + "\nAvailable RAM: " + mb(available)
                + "\nThis app process: " + mb(process.getTotalPss() * 1024L)
                + "\n\nAndroid thermal status: " + thermal
                + "\n\nGPU frequency and CPU governor are not exposed to this app on this device. Values here are monitoring only; they do not force clocks or clear other apps from memory.";
        new dev.peanuts.ui.Sheet(activity).setTitle("Performance monitor")
                .setMessage(message)
                .setPositiveButton("Refresh", (dialog, which) -> { dialog.dismiss(); show(activity); })
                .setNegativeButton("Close", null).show();
    }

    private static String mb(long bytes) {
        return String.format(java.util.Locale.ROOT, "%.0f MB", bytes / 1048576.0);
    }

    private static String thermalLabel(Context context) {
        if (Build.VERSION.SDK_INT < 29) return "Not available on this Android version";
        try {
            PowerManager pm = (PowerManager) context.getSystemService(Context.POWER_SERVICE);
            if (pm == null) return "Unavailable";
            switch (pm.getCurrentThermalStatus()) {
                case PowerManager.THERMAL_STATUS_NONE: return "Normal";
                case PowerManager.THERMAL_STATUS_LIGHT: return "Light";
                case PowerManager.THERMAL_STATUS_MODERATE: return "Moderate";
                case PowerManager.THERMAL_STATUS_SEVERE: return "Severe";
                case PowerManager.THERMAL_STATUS_CRITICAL: return "Critical";
                case PowerManager.THERMAL_STATUS_EMERGENCY: return "Emergency";
                case PowerManager.THERMAL_STATUS_SHUTDOWN: return "Shutdown";
                default: return "Unknown";
            }
        } catch (RuntimeException e) {
            return "Unavailable";
        }
    }
}
