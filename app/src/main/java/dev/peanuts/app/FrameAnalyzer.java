package dev.peanuts.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Locale;

/** Lightweight per-session frame-time sampler. Samples existing host counters; it never changes game settings. */
final class FrameAnalyzer {
    private static final String PREFIX = "frame_analyzer_";
    private static final int WINDOW = 120;
    private static final ArrayDeque<Float> frameWindow = new ArrayDeque<>();
    private static final ArrayDeque<Float> gpuWindow = new ArrayDeque<>();
    private static String game = "";
    private static long samples, stutters, gpuBound;
    private static double fpsSum;
    private static boolean active;

    private FrameAnalyzer() {}

    static synchronized void begin(String name) {
        game = name == null ? "Unknown game" : name;
        samples = stutters = gpuBound = 0;
        fpsSum = 0;
        frameWindow.clear();
        gpuWindow.clear();
        active = true;
    }

    /** fps[] is Native.fps: game FPS, presented FPS, frame ms, FG state, images/frame, GPU ms. */
    static synchronized void sample(Context context, float[] fps) {
        if (!active || fps == null || fps.length < 6) return;
        float rate = fps[0], frame = fps[2], gpu = fps[5];
        if (!finite(rate) || !finite(frame) || rate <= 0 || frame <= 0) return;
        samples++;
        fpsSum += rate;
        if (frame >= 33.3f) stutters++;
        if (finite(gpu) && gpu >= frame * 0.90f) gpuBound++;
        add(frameWindow, frame);
        if (finite(gpu) && gpu >= 0) add(gpuWindow, gpu);
        if (samples % 4 == 0) persist(context);
    }

    static synchronized void finish(Context context) {
        if (active) persist(context);
        active = false;
    }

    private static void add(ArrayDeque<Float> q, float value) {
        q.addLast(value);
        while (q.size() > WINDOW) q.removeFirst();
    }

    private static boolean finite(float v) { return !Float.isNaN(v) && !Float.isInfinite(v); }

    private static float percentile(ArrayDeque<Float> q, double p) {
        if (q.isEmpty()) return Float.NaN;
        ArrayList<Float> sorted = new ArrayList<>(q);
        Collections.sort(sorted);
        return sorted.get(Math.min(sorted.size() - 1, (int) Math.ceil(p * sorted.size()) - 1));
    }

    private static void persist(Context c) {
        float avg = samples == 0 ? 0 : (float) (fpsSum / samples);
        c.getSharedPreferences("peanuts", Context.MODE_PRIVATE).edit()
                .putString(PREFIX + "game", game)
                .putLong(PREFIX + "samples", samples)
                .putLong(PREFIX + "stutters", stutters)
                .putLong(PREFIX + "gpu_bound", gpuBound)
                .putFloat(PREFIX + "avg_fps", avg)
                .putFloat(PREFIX + "p95_frame", percentile(frameWindow, .95))
                .putFloat(PREFIX + "p95_gpu", percentile(gpuWindow, .95))
                .putLong(PREFIX + "saved_at", System.currentTimeMillis())
                .apply();
    }

    static void show(Activity a) {
        android.content.SharedPreferences p = a.getSharedPreferences("peanuts", Context.MODE_PRIVATE);
        long n = p.getLong(PREFIX + "samples", 0);
        LinearLayout body = new LinearLayout(a);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(a, 18), dp(a, 10), dp(a, 18), dp(a, 8));
        if (n == 0) {
            body.addView(line(a, "Belum ada data. Jalankan game beberapa saat, lalu buka analyzer ini lagi."));
        } else {
            body.addView(line(a, "Game: " + p.getString(PREFIX + "game", "Unknown")));
            body.addView(line(a, String.format(Locale.ROOT, "Rata-rata FPS: %.1f", p.getFloat(PREFIX + "avg_fps", 0))));
            body.addView(line(a, String.format(Locale.ROOT, "P95 frame time: %.1f ms", p.getFloat(PREFIX + "p95_frame", 0))));
            float gpu = p.getFloat(PREFIX + "p95_gpu", Float.NaN);
            body.addView(line(a, Float.isNaN(gpu) ? "P95 GPU time: unavailable" : String.format(Locale.ROOT, "P95 GPU time: %.1f ms", gpu)));
            body.addView(line(a, "Lonjakan ≥33,3 ms: " + p.getLong(PREFIX + "stutters", 0) + " sampel"));
            body.addView(line(a, "Sampel GPU-bound*: " + p.getLong(PREFIX + "gpu_bound", 0)));
            body.addView(line(a, "Jumlah sampel: " + n));
            body.addView(line(a, "*GPU time ≥90% dari frame time; indikator perkiraan, bukan diagnosis pasti."));
            body.addView(line(a, "Data diperbarui selama game berjalan. Sampling sekitar 2 kali per detik."));
        }
        new dev.peanuts.ui.Sheet(a).setTitle("Stutter Analyzer")
                .setView(body).setPositiveButton("Close", null).show();
    }

    private static TextView line(Context c, String s) {
        TextView v = new TextView(c);
        v.setText(s);
        v.setTextSize(14);
        v.setPadding(0, dp(c, 5), 0, dp(c, 5));
        return v;
    }

    private static int dp(Context c, int v) {
        return (int) (v * c.getResources().getDisplayMetrics().density + .5f);
    }
}
