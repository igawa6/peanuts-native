package dev.peanuts.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.PowerManager;
import android.view.Gravity;
import android.view.View;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.ArrayDeque;
import java.util.Locale;

/** Live, read-only thermal diagnostics. Android does not expose privileged CPU/GPU junction sensors to ordinary apps. */
final class PerformanceMonitor {
    private static final int HISTORY = 60;
    private PerformanceMonitor() {}

    static void show(Activity activity) {
        final PowerManager power = (PowerManager) activity.getSystemService(Context.POWER_SERVICE);
        final TextView battery = line(activity, "Battery temperature: reading…");
        final TextView status = line(activity, "Thermal status: reading…");
        final TextView headroom = line(activity, "Thermal headroom: checking…");
        final TextView sensors = line(activity, "CPU/GPU sensors: checking…");
        final TextView note = line(activity, "Monitoring only. This screen does not change clocks, fan curves or thermal limits.");
        final ThermalGraph graph = new ThermalGraph(activity);
        LinearLayout body = new LinearLayout(activity);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(activity, 18), dp(activity, 10), dp(activity, 18), dp(activity, 8));
        body.addView(battery);
        body.addView(status);
        body.addView(headroom);
        body.addView(sensors);
        body.addView(graph, new LinearLayout.LayoutParams(-1, dp(activity, 116)));
        note.setTextSize(12);
        body.addView(note);

        AlertDialog dialog = new dev.peanuts.ui.Sheet(activity).setTitle("Thermal monitor")
                .setView(body)
                .setPositiveButton("Close", null).create();
        Handler handler = new Handler(Looper.getMainLooper());
        Runnable poll = new Runnable() {
            @Override public void run() {
                if (!dialog.isShowing() || activity.isFinishing()) return;
                Intent sample = activity.registerReceiver(null, new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
                int raw = sample == null ? Integer.MIN_VALUE : sample.getIntExtra(android.os.BatteryManager.EXTRA_TEMPERATURE, Integer.MIN_VALUE);
                if (raw != Integer.MIN_VALUE) {
                    float c = raw / 10f;
                    battery.setText(String.format(Locale.ROOT, "Battery temperature: %.1f °C", c));
                    graph.add(c);
                } else battery.setText("Battery temperature: unavailable");
                status.setText("Android thermal status: " + thermalStatus(power));
                float h = thermalHeadroom(power);
                headroom.setText(Float.isNaN(h) ? "Thermal headroom: unavailable" :
                        String.format(Locale.ROOT, "Thermal headroom: %.2f (higher means less headroom)", h));
                sensors.setText("CPU/GPU junction sensors: not exposed to ordinary apps on this device");
                graph.invalidate();
                handler.postDelayed(this, 2000);
            }
        };
        dialog.setOnDismissListener(d -> handler.removeCallbacks(poll));
        dialog.show();
        poll.run();
    }

    private static TextView line(Context c, String text) {
        TextView v = new TextView(c);
        v.setText(text);
        v.setTextSize(14);
        v.setPadding(0, dp(c, 5), 0, dp(c, 5));
        return v;
    }

    private static int dp(Context c, int value) {
        return (int) (value * c.getResources().getDisplayMetrics().density + 0.5f);
    }

    private static String thermalStatus(PowerManager pm) {
        if (Build.VERSION.SDK_INT < 29) return "Unavailable (requires Android 10+)";
        if (pm == null) return "Unavailable";
        try {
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
        } catch (RuntimeException e) { return "Unavailable"; }
    }

    private static float thermalHeadroom(PowerManager pm) {
        if (Build.VERSION.SDK_INT < 30 || pm == null) return Float.NaN;
        try {
            float value = pm.getThermalHeadroom(0);
            return Float.isNaN(value) || Float.isInfinite(value) || value < 0 ? Float.NaN : value;
        } catch (RuntimeException e) { return Float.NaN; }
    }

    /** Small rolling battery-temperature history; no synthetic CPU/GPU temperatures are plotted. */
    private static final class ThermalGraph extends View {
        private final ArrayDeque<Float> values = new ArrayDeque<>();
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        ThermalGraph(Context c) { super(c); setMinimumHeight(dp(c, 100)); }
        void add(float value) {
            if (!values.isEmpty() && Math.abs(values.peekLast() - value) < 0.05f) return;
            values.addLast(value);
            while (values.size() > HISTORY) values.removeFirst();
        }
        @Override protected void onDraw(Canvas canvas) {
            super.onDraw(canvas);
            float left = dp(getContext(), 8), right = getWidth() - left;
            float top = dp(getContext(), 14), bottom = getHeight() - dp(getContext(), 20);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(dp(getContext(), 1));
            paint.setColor(0xff808080);
            canvas.drawLine(left, bottom, right, bottom, paint);
            paint.setStyle(Paint.Style.FILL);
            paint.setTextSize(dp(getContext(), 11));
            paint.setColor(0xff808080);
            canvas.drawText("Battery °C · last " + HISTORY + " samples (2 s interval)", left, dp(getContext(), 11), paint);
            if (values.size() < 2) {
                canvas.drawText("Collecting temperature history…", left, (top + bottom) / 2, paint);
                return;
            }
            float min = Float.MAX_VALUE, max = -Float.MAX_VALUE;
            for (float v : values) { min = Math.min(min, v); max = Math.max(max, v); }
            if (max - min < 1f) { min -= 1f; max += 1f; }
            Path path = new Path();
            int i = 0, n = values.size();
            for (float v : values) {
                float x = left + (right - left) * i++ / (n - 1f);
                float y = bottom - (v - min) / (max - min) * (bottom - top);
                if (i == 1) path.moveTo(x, y); else path.lineTo(x, y);
            }
            paint.setColor(0xff3f8fcb);
            paint.setStrokeWidth(dp(getContext(), 2));
            paint.setStyle(Paint.Style.STROKE);
            canvas.drawPath(path, paint);
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(0xff808080);
            canvas.drawText(String.format(Locale.ROOT, "%.1f–%.1f °C", min, max), left, getHeight() - dp(getContext(), 3), paint);
        }
    }
}
