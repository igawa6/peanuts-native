package dev.peanuts.app;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.text.DateFormat;
import java.util.Date;

/**
 * Reports the host's last observable pipeline warm-up state. This is deliberately
 * not presented as a Vulkan cache inventory: the host exposes pending pipeline
 * work, not cache hit rates, cache files, or persistent cache size.
 */
final class ShaderCacheStatus {
    private static final String PREFIX = "shader_cache_status_";

    private ShaderCacheStatus() {}

    static void record(Context context, String game, int waiting) {
        SharedPreferences p = Prefs.of(context);
        p.edit()
                .putString(PREFIX + "game", game == null ? "Unknown game" : game)
                .putInt(PREFIX + "waiting", waiting)
                .putLong(PREFIX + "observed_at", System.currentTimeMillis())
                .apply();
    }

    static void show(Activity activity) {
        SharedPreferences p = Prefs.of(activity);
        long at = p.getLong(PREFIX + "observed_at", 0);
        LinearLayout body = new LinearLayout(activity);
        body.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(activity, 18);
        body.setPadding(pad, dp(activity, 10), pad, dp(activity, 8));
        if (at == 0) {
            body.addView(line(activity, "Belum ada status pipeline dari sesi game."));
            body.addView(line(activity, "Jalankan game yang mendukung laporan pipeline, lalu periksa lagi."));
        } else {
            int waiting = p.getInt(PREFIX + "waiting", -1);
            body.addView(line(activity, "Game terakhir: " + p.getString(PREFIX + "game", "Unknown game")));
            body.addView(line(activity, waiting == 0
                    ? "Pipeline yang sedang menunggu: 0"
                    : "Pipeline yang sedang menunggu: " + waiting));
            body.addView(line(activity, "Terakhir diamati: " + DateFormat.getDateTimeInstance().format(new Date(at))));
            body.addView(line(activity, "0 berarti tidak ada pekerjaan pipeline tertunda pada saat sampel; bukan bukti semua shader tersimpan di cache."));
        }
        body.addView(line(activity, "Cache hit rate, ukuran cache Vulkan, dan jumlah shader tersimpan tidak diekspos oleh API host ini; status tersebut tidak dapat dipastikan dari launcher."));
        body.addView(line(activity, "Data diperbarui saat game berjalan dan host menyediakan status pipeline."));
        new dev.peanuts.ui.Sheet(activity).setTitle("Shader Cache Status")
                .setView(body).setPositiveButton("Close", null).show();
    }

    private static TextView line(Context context, String text) {
        TextView view = new TextView(context);
        view.setText(text);
        view.setTextSize(14);
        view.setPadding(0, dp(context, 5), 0, dp(context, 5));
        return view;
    }

    private static int dp(Context context, int value) {
        return (int) (value * context.getResources().getDisplayMetrics().density + .5f);
    }
}
