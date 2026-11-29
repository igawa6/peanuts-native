package dev.peanuts.build;

import android.app.job.JobInfo;
import android.app.job.JobParameters;
import android.app.job.JobScheduler;
import android.app.job.JobService;
import android.content.ComponentName;
import android.content.Context;
import android.util.Log;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

import dev.peanuts.PeanutsPrefs;

/**
 * Build kits ready ahead (Settings › App › Build kits): a daily check, on Wi-Fi unless Use mobile data is on, downloads the kits the phone lacks, so a build
 * starts at once and works without internet. "For my games" takes the library's games (the newest scan's, kept in files/peanuts/kits/library.txt), "For all
 * games" every game of the manifest, "Only when I build" none. A scan that finds a new game asks for one check now.
 */
public final class KitsAhead extends JobService {
    private static final String TAG = "PeanutsKits";
    static final int DAILY = 0x6b697401, NOW = 0x6b697402;
    private volatile Thread worker;

    /** The daily check as the setting says (an app start, a scan, a change of the setting); a pending daily check keeps its time */
    public static void schedule(Context c) {
        JobScheduler js = c.getSystemService(JobScheduler.class);
        if (js == null) return;
        if (!Kits.remote() || PeanutsPrefs.kitsAhead(c).equals("build")) { js.cancel(DAILY); js.cancel(NOW); return; }
        JobInfo pending = js.getPendingJob(DAILY);
        int net = network(c);
        if (pending != null && pending.getNetworkType() == net) return;
        js.schedule(job(c, DAILY).setPeriodic(24 * 3600_000L).build());
    }

    /** One check as soon as the network allows (a new game in the library, Check now) */
    public static void now(Context c) {
        JobScheduler js = c.getSystemService(JobScheduler.class);
        if (js == null || !Kits.remote() || PeanutsPrefs.kitsAhead(c).equals("build")) return;
        js.schedule(job(c, NOW).build());
    }

    private static int network(Context c) { return PeanutsPrefs.kitsMobile(c) ? JobInfo.NETWORK_TYPE_ANY : JobInfo.NETWORK_TYPE_UNMETERED; }

    private static JobInfo.Builder job(Context c, int id) {
        return new JobInfo.Builder(id, new ComponentName(c, KitsAhead.class)).setRequiredNetworkType(network(c));
    }

    /** The newest scan's games (Library): kept for the check, and a game not seen before asks for a check now */
    public static void library(Context c, List<String> titleIds) {
        if (!Kits.remote()) return;
        File f = new File(Kits.dir(c), "library.txt");
        Set<String> before = new LinkedHashSet<>(read(f));
        Set<String> now = new LinkedHashSet<>(titleIds);
        if (!now.equals(before)) {
            try {
                File d = f.getParentFile();
                if (!d.isDirectory() && !d.mkdirs()) throw new IOException("cannot make " + d);
                Files.write(f.toPath(), String.join("\n", now).getBytes(StandardCharsets.UTF_8));
            } catch (IOException e) { Log.w(TAG, "library: " + e); }
        }
        schedule(c);
        if (!before.containsAll(now)) now(c);
    }

    /** The games whose kits this phone keeps, as the setting says */
    public static Collection<String> wanted(Context c) {
        switch (PeanutsPrefs.kitsAhead(c)) {
            case "all": return Kits.all(c);
            case "build": return new ArrayList<>();
            default: return read(new File(Kits.dir(c), "library.txt"));
        }
    }

    private static List<String> read(File f) {
        try { return new ArrayList<>(Arrays.asList(new String(Files.readAllBytes(f.toPath()), StandardCharsets.UTF_8).split("\n"))); }
        catch (IOException e) { return new ArrayList<>(); }
    }

    @Override public boolean onStartJob(JobParameters p) {
        worker = new Thread(() -> {
            Kits.ahead(this, wanted(this), s -> Log.i(TAG, s));
            jobFinished(p, false);
        }, "kits-ahead");
        worker.start();
        return true;
    }

    @Override public boolean onStopJob(JobParameters p) {
        Thread t = worker;
        if (t != null) t.interrupt();
        return true;   // the network went or Android needs the time: again later
    }
}
