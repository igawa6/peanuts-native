// The way on after an update that failed: UpdatePage, Updates and ApkDownload as they are, over stand-ins of Android (tests/test_app_update.py). Each case is
// what a player does: opens the page, presses a button by its words, or Settings' Check for updates. Args: a work folder, then the cases; prints "ok <n>" or throws
package dev.peanuts.ui;

import android.app.Activity;
import android.app.Application;
import android.content.Context;
import android.content.Intent;
import android.net.ConnectivityManager;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;

import java.io.File;
import java.io.IOException;
import java.net.UnknownHostException;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Random;

import dev.peanuts.update.ApkCheck;
import dev.peanuts.update.ApkDownload;
import dev.peanuts.update.Install;
import dev.peanuts.update.Offer;
import dev.peanuts.update.Problem;
import dev.peanuts.update.TestRelease;
import dev.peanuts.update.Updates;
import dev.peanuts.update.Updates.Phase;

public final class UpdatePageJvmTest {
    private static int n;
    private static String now = "";

    private static void eq(Object want, Object got, String what) {
        n++;
        if (!want.equals(got)) throw new AssertionError(now + ": " + what + ": want " + want + ", got " + got);
    }

    /** The releases as GitHub lists them now; asked counts the checks */
    static final class Releases implements Updates.Source {
        volatile Offer offer;
        volatile IOException fail;
        volatile int asked;
        @Override public Offer newest() throws IOException { asked++; if (fail != null) throw fail; return offer; }
        @Override public boolean beta() { return false; }
        @Override public String notes() { return null; }
        @Override public void picture(Context c, String url, int maxEdge, java.util.function.Consumer<android.graphics.Bitmap> got) { got.accept(null); }
    }

    static final Releases SRC = new Releases();
    static final Activity HOME = new Activity();
    static final byte[] FILE = new byte[3 << 20];
    static { new Random(1).nextBytes(FILE); }
    static final String SHA = sha(FILE);
    static final List<String> OVER = List.of("Open release page", "Check again");
    static File files;   // the release's files, served by TestRelease
    static UpdatePage page;

    static String sha(byte[] b) { java.security.MessageDigest md = ApkDownload.digest(); md.update(b); return ApkDownload.hex(md); }

    static Offer offer(String v, long size, String sha256) {
        return new Offer("v" + v, v, "", v + ".apk", "https://github.com/o/r/releases/download/v" + v + "/" + v + ".apk", size, sha256, "GitHub", "https://github.com/o/r/releases", false,
                u -> u.startsWith("https://github.com/"));
    }

    static void publish(String v, byte[] file) throws IOException { Files.write(new File(files, v + ".apk").toPath(), file); }
    static void serve(String... more) throws IOException {
        Map<String, String> o = new java.util.HashMap<>(Map.of("dir", files.getPath()));
        for (int i = 0; i < more.length; i += 2) o.put(more[i], more[i + 1]);
        TestRelease.list(o);
    }

    // ---- what the player sees and presses

    private static void buttons(View v, List<Button> into) {
        if (v instanceof Button) into.add((Button) v);
        if (v instanceof ViewGroup) for (int i = 0; i < ((ViewGroup) v).getChildCount(); i++) buttons(((ViewGroup) v).getChildAt(i), into);
    }

    static List<String> labels() {
        List<Button> l = new ArrayList<>();
        buttons(page.content, l);
        List<String> s = new ArrayList<>();
        for (Button b : l) s.add(b.getText().toString());
        return s;
    }

    static void press(String label) {
        List<Button> l = new ArrayList<>();
        buttons(page.content, l);
        for (Button b : l) if (b.getText().toString().equals(label)) { b.performClick(); return; }
        throw new AssertionError(now + ": no button \"" + label + "\" in " + Updates.phase() + ", only " + labels());
    }

    /** Settings, App, Check for updates */
    static void settings() {
        HOME.started = null;
        UpdatePage.checkNow(HOME, SRC);
        eq(UpdatePage.class, HOME.started.of, "Check for updates opens the page");
    }

    static void until(Phase p) { Looper.run(() -> Updates.phase() == p, () -> now + ": waits for " + p + ", is " + Updates.phase() + (Updates.problem() == null ? "" : " " + Updates.problem().getMessage())); }

    static void failed(Problem.Why why, Phase in) {
        until(Phase.FAILED);
        eq(why, Updates.problem().why, "why");
        eq(in, Updates.failedIn(), "failed in");
    }

    static void question() { Looper.run(() -> Install.told != null, () -> now + ": nothing handed to Android"); Install.told.ask(new Intent("confirm")); }
    static void answer(int status, String message) { Install.Told t = Install.told; Install.told = null; t.failed(ApkCheck.status(status, message)); }

    // ---- the cases

    /** Version 1.1.0 is on offer, its file as the release lists it, and the page shows it; 1.2.0 is not out yet */
    static void begin() throws IOException {
        SRC.fail = null;
        SRC.offer = offer("1.1.0", FILE.length, SHA);
        Install.apk = Install.OWN;
        ConnectivityManager.metered = false;
        ApkDownload.clear(new File(HOME.getCacheDir(), "app-update"));   // nothing of the case before
        serve();
        publish("1.1.0", FILE);
        publish("1.2.0", FILE);
        if (page == null) {
            UpdatePage.onStart(HOME, SRC, true);
            for (Application.ActivityLifecycleCallbacks c : HOME.getApplication().callbacks) c.onActivityResumed(HOME);
        } else UpdatePage.betaChanged(HOME, true);
        until(Phase.FOUND);
        eq("v1.1.0", Updates.offer().tag, "the old release is on offer");
        page = new UpdatePage();
        page.onCreate(null);
        page.onStart();
    }

    /** An update of 1.1.0 that ends for good, the way it does on the phone */
    static void end(String how) throws IOException {
        Problem.Why why = Problem.Why.valueOf(how.replaceAll("@.*", ""));
        if (how.endsWith("@android")) {   // Android's own answer, after it was asked
            press("Update");
            until(Phase.INSTALLING);
            question();
            switch (why) {
                case OTHER_SIGNER: answer(5, "INSTALL_FAILED_UPDATE_INCOMPATIBLE"); break;
                case OLDER: answer(4, "INSTALL_FAILED_VERSION_DOWNGRADE"); break;
                case ANDROID: answer(7, null); break;
                case BLOCKED: answer(2, null); break;
                case ABORTED: answer(3, null); break;
                default: answer(5, null); break;
            }
            failed(why, Phase.INSTALLING);
            return;
        }
        switch (why) {
            case GONE: Files.delete(new File(files, "1.1.0.apk").toPath()); break;
            case NO_CHECKSUM: again(offer("1.1.0", FILE.length, null)); break;
            case TOO_BIG: again(offer("1.1.0", (1L << 30) + 1, SHA)); break;
            case OTHER_APP: Install.apk = new ApkCheck.Facts("another.app", 2, Collections.singleton("key")); break;
            case OTHER_SIGNER: Install.apk = new ApkCheck.Facts("app", 2, Collections.singleton("another key")); break;
            case OLDER: Install.apk = new ApkCheck.Facts("app", 0, Collections.singleton("key")); break;
            case ANDROID: Install.apk = null; break;
            default: throw new AssertionError(how);
        }
        press("Update");
        failed(why, Phase.RUNNING);
    }

    private static void again(Offer o) { SRC.offer = o; settings(); until(Phase.FOUND); }

    /** 1.2.0 is out and its update works: a check finds it */
    static void next(Runnable check) {
        SRC.offer = offer("1.2.0", FILE.length, SHA);
        Install.apk = Install.OWN;
        int asked = SRC.asked;
        check.run();
        eq(Phase.CHECKING, Updates.phase(), "a check runs");
        until(Phase.FOUND);
        eq(asked + 1, SRC.asked, "asked once");
        eq("v1.2.0", Updates.offer().tag, "the new release is on offer");
        press("Update");
        until(Phase.INSTALLING);   // downloaded and checked
        eq("v1.2.0", ApkDownload.kept(new File(HOME.getCacheDir(), "app-update")).tag, "its file");
        question();
        answer(3, null);
    }

    /** Settings' Check for updates leaves this as it is: nothing asked, the same state and the same buttons */
    static void stays(String what) {
        Phase p = Updates.phase(); Problem why = Updates.problem(); int asked = SRC.asked; List<String> l = labels();
        settings();
        eq(p, Updates.phase(), what + ": the state");
        eq(asked, SRC.asked, what + ": no check");
        eq(String.valueOf(why), String.valueOf(Updates.problem()), what + ": why");
        eq(l, labels(), what + ": the buttons");
    }

    /** What is there of 1.1.0 stays through a check that finds it again, and its download goes on */
    static void partial() throws IOException {
        serve("kbs", "400");   // 3 MB in about 8 seconds: time to press Pause
        press("Update");
        Looper.run(() -> Updates.done() >= 512 << 10, () -> "no download");
        stays("a download that runs");
        press("Pause");
        until(Phase.PAUSED);
        stays("a paused download");
        serve();
        Files.delete(new File(files, "1.1.0.apk").toPath());
        press("Go on");
        failed(Problem.Why.GONE, Phase.RUNNING);
        long kept = Updates.done();
        eq(true, kept >= 512 << 10 && kept < FILE.length, "a part of it is there: " + kept);
        publish("1.1.0", FILE);
        press("Check again");
        until(Phase.PAUSED);
        eq(kept, Updates.done(), "the part stays");
        long[] least = {Long.MAX_VALUE};
        Runnable watch = () -> { if (Updates.phase() == Phase.RUNNING) least[0] = Math.min(least[0], Updates.done()); };
        Updates.listen(watch);
        press("Go on");
        until(Phase.INSTALLING);
        Updates.unlisten(watch);
        eq(kept, least[0], "it goes on where it stopped");
        question();
        eq(true, Updates.asks(), "Android asks");
        stays("Android's question");
        eq(true, Updates.asks(), "Android still asks");
        answer(3, null);
    }

    /** The check after it can fail too, and be made again */
    static void offline() throws IOException {
        end("GONE");
        SRC.fail = new UnknownHostException("api.github.com");
        press("Check again");
        failed(Problem.Why.CHECK_OFFLINE, Phase.CHECKING);
        eq(List.of("Check again", "Open release page"), labels(), "the buttons of a check that failed");
        SRC.fail = null;
        next(() -> press("Check again"));
    }

    /** A file that is whole but may not be installed: the same release again is not handed to Android by the check */
    static void whole() throws IOException {
        end("OLDER");
        Install.told = null;
        press("Check again");
        until(Phase.READY);
        eq(List.of("Install", "Later"), labels(), "the player decides");
        eq(true, Install.told == null, "nothing handed to Android");
    }

    public static void main(String[] a) throws Exception {
        Context.root = new File(a[0], "app");
        files = new File(a[0], "releases");
        Files.createDirectories(files.toPath());
        Files.createDirectories(HOME.getCacheDir().toPath());
        Files.write(new File(files, "releases.json").toPath(), "[]".getBytes("US-ASCII"));
        for (int i = 1; i < a.length; i++) {
            now = a[i];
            begin();
            String[] c = a[i].split(":");
            switch (c[0]) {
                case "page": end(c[1]); eq(OVER, labels(), "the buttons"); next(() -> press("Check again")); break;
                case "settings": end(c[1]); next(UpdatePageJvmTest::settings); break;
                case "stays":
                    if (c[1].equals("METERED")) { ConnectivityManager.metered = true; press("Update"); failed(Problem.Why.METERED, Phase.RUNNING); }
                    else if (c[1].equals("NOT_ALLOWED")) { HOME.getPackageManager().installs = false; press("Update"); failed(Problem.Why.NOT_ALLOWED, Phase.INSTALLING); HOME.getPackageManager().installs = true; }
                    else end(c[1]);
                    stays(c[1]);
                    break;
                case "partial": partial(); break;
                case "offline": offline(); break;
                case "whole": whole(); break;
                default: throw new AssertionError(a[i]);
            }
            page.onStop();
        }
        System.out.println("ok " + n);
    }
}
