"""The notice "The game stopped unexpectedly" over several stops, and over a launcher screen that Android makes again (a fold, dark mode).
The app's own ExitWatch, ExitNotice, LogDigest and Errors run as they are, with the digest's tables from packer/. Stand-ins: Android (one main looper with a clock of its
own, the list of processes, dialogs, the assets), the launcher's activity, which only calls ExitWatch as MainActivity does, and the classes behind the notice's buttons.

A dialog stand-in does what Android's Dialog does when its activity is destroyed: the window is taken away, nobody tells the dialog, and isShowing() stays true
(KitsUi.progress has the same check for the same reason). Skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'app/src/main/java/dev/peanuts/app'
REAL = [APP / (n + '.java') for n in ('ExitWatch', 'ExitNotice', 'LogDigest', 'Errors')]

# class -> its source without the package line: only what the sources above call
STUBS = {
    'android/Phone': '''
import android.app.*; import java.util.*;
/** The main thread with its clock (run: it works for so long), the processes Android lists, and the ends it wrote down */
public final class Phone {
    private static final class Msg { long at; Runnable r; }
    private static final List<Msg> queue = new ArrayList<>();
    private static long now;
    public static final List<ActivityManager.RunningAppProcessInfo> running = new ArrayList<>();
    public static final List<ApplicationExitInfo> ends = new ArrayList<>();   // the newest first
    public static volatile java.util.concurrent.CountDownLatch slow = new java.util.concurrent.CountDownLatch(0);   // not at 0: a read of the app's assets waits for it
    public static java.io.File files, packer;
    public static synchronized long now() { return now; }
    public static synchronized void post(Runnable r, long delay) { Msg m = new Msg(); m.at = now + delay; m.r = r; queue.add(m); }
    public static synchronized void remove(Runnable r) { queue.removeIf(m -> m.r == r); }
    private static synchronized Runnable next(long end) {
        Msg first = null;
        for (Msg m : queue) if (m.at <= end && (first == null || m.at < first.at)) first = m;
        if (first == null) return null;
        queue.remove(first);
        now = Math.max(now, first.at);
        return first.r;
    }
    public static void run(long ms) throws InterruptedException {
        for (long end = now() + ms; ; ) {
            if (slow.getCount() == 0) for (Thread t : Thread.getAllStackTraces().keySet()) if (t.getName().equals("exit-digest")) t.join();   // it takes no time on this clock
            Runnable r = next(end);
            if (r == null) { synchronized (Phone.class) { now = end; } return; }
            r.run();
        }
    }
}''',
    'android/os/Looper': 'public class Looper { public static Looper getMainLooper() { return null; } }',
    'android/os/Handler': '''public class Handler { public Handler(Looper l) {} public boolean post(Runnable r) { android.Phone.post(r, 0); return true; }
    public boolean postDelayed(Runnable r, long ms) { android.Phone.post(r, ms); return true; } public void removeCallbacks(Runnable r) { android.Phone.remove(r); } }''',
    'android/os/Process': 'public class Process { public static int myPid() { return 1; } public static void killProcess(int pid) {} }',
    'android/content/Context': '''public class Context {
    public java.io.File getFilesDir() { return android.Phone.files; }
    public String getPackageName() { return "dev.peanuts.app"; }
    public android.content.res.AssetManager getAssets() { return new android.content.res.AssetManager(); }
    public <T> T getSystemService(Class<T> k) { return k.cast(new android.app.ActivityManager()); } }''',
    'android/content/DialogInterface': 'public interface DialogInterface { interface OnClickListener { void onClick(DialogInterface d, int which); } }',
    'android/content/res/AssetManager': '''public class AssetManager { public java.io.InputStream open(String name) throws java.io.IOException {
    try { android.Phone.slow.await(); } catch (InterruptedException e) { throw new java.io.IOException(e); }
    return new java.io.FileInputStream(new java.io.File(android.Phone.packer, name.substring(name.lastIndexOf('/') + 1))); } }''',
    'android/app/ActivityManager': '''public class ActivityManager {
    public static class RunningAppProcessInfo { public static final int IMPORTANCE_VISIBLE = 200; public int pid; public String processName; }
    public java.util.List<RunningAppProcessInfo> getRunningAppProcesses() { return android.Phone.running; }
    public java.util.List<ApplicationExitInfo> getHistoricalProcessExitReasons(String p, int pid, int max) {
        java.util.List<ApplicationExitInfo> l = new java.util.ArrayList<>(android.Phone.ends); l.removeIf(e -> e.pid != pid); return l; } }''',
    'android/app/ApplicationExitInfo': '''public class ApplicationExitInfo { public int pid; public long at;
    public long getTimestamp() { return at; } public String getProcessName() { return "dev.peanuts.app:game"; } public int getReason() { return 5; }
    public int getStatus() { return 11; } public String getDescription() { return "crash"; } public int getImportance() { return 100; } }''',
    # Android's activity: destroy() takes its windows away, and tells no dialog
    'android/app/Activity': '''public class Activity extends android.content.Context {
    private boolean destroyed;
    public boolean isDestroyed() { return destroyed; }
    public boolean isFinishing() { return false; }
    public void destroy() { destroyed = true; for (AlertDialog d : AlertDialog.shown) if (d.a == this) d.attached = false; } }''',
    'android/app/AlertDialog': '''
import android.content.*; import java.util.*;
public class AlertDialog implements DialogInterface {
    public static final List<AlertDialog> shown = new ArrayList<>();   // every dialog show() was called on, in that order
    final Activity a; boolean showing, attached; public String title, message; final Map<String, OnClickListener> buttons = new HashMap<>();
    AlertDialog(Activity a) { this.a = a; }
    void show() {
        if (a.isDestroyed()) throw new IllegalStateException("BadTokenException: the activity is gone");
        showing = true;
        shown.add(this);
        android.Phone.post(() -> attached = showing && !a.isDestroyed(), 0);   // its window is attached with its first frame
    }
    public boolean isShowing() { return showing; }
    public void dismiss() { showing = attached = false; }
    public android.view.Window getWindow() { return () -> () -> attached; }
    /** What the player sees: a dialog whose window is there */
    public static AlertDialog top() { for (int i = shown.size(); i-- > 0; ) if (shown.get(i).attached) return shown.get(i); return null; }
    public void press(String button) { if (!buttons.containsKey(button)) throw new AssertionError(button + " is not among " + buttons.keySet()); OnClickListener l = buttons.get(button); if (l != null) l.onClick(this, 0); dismiss(); }
    public static class Builder {
        private final AlertDialog d;
        public Builder(Context c) { d = new AlertDialog((Activity) c); }
        public Builder setTitle(CharSequence t) { d.title = t.toString(); return this; }
        public Builder setMessage(CharSequence t) { d.message = t.toString(); return this; }
        public Builder setItems(CharSequence[] items, OnClickListener l) { return this; }
        public Builder setPositiveButton(CharSequence t, OnClickListener l) { d.buttons.put(t.toString(), l); return this; }
        public Builder setNeutralButton(CharSequence t, OnClickListener l) { return setPositiveButton(t, l); }
        public Builder setNegativeButton(CharSequence t, OnClickListener l) { return setPositiveButton(t, l); }
        public AlertDialog show() { d.show(); return d; }
    }
}''',
    'android/view/View': 'public interface View { boolean isAttachedToWindow(); }',
    'android/view/Window': 'public interface Window { View getDecorView(); }',
    'android/text/Spanned': 'public interface Spanned { int SPAN_EXCLUSIVE_EXCLUSIVE = 33; }',
    'android/text/SpannableString': '''public class SpannableString implements CharSequence { private final String s; public SpannableString(CharSequence s) { this.s = s.toString(); }
    public void setSpan(Object what, int from, int to, int flags) {} public int length() { return s.length(); } public char charAt(int i) { return s.charAt(i); }
    public CharSequence subSequence(int a, int b) { return s.substring(a, b); } @Override public String toString() { return s; } }''',
    'android/text/style/RelativeSizeSpan': 'public class RelativeSizeSpan { public RelativeSizeSpan(float f) {} }',
    'dev/peanuts/ui/Sheet': 'public class Sheet extends android.app.AlertDialog.Builder { public Sheet(android.content.Context c) { super(c); } }',
    'dev/peanuts/ui/BuildLogUi': 'public class BuildLogUi { public static void shareLog(android.app.Activity a, String id, String name, java.io.File log, Runnable share) {} }',
    'dev/peanuts/app/BuildConfig': 'class BuildConfig { static final String VERSION_NAME = "0", NX_COMMIT = "0"; }',
    'dev/peanuts/app/LogProvider': 'class LogProvider { static final String DIGEST = ".digest.txt"; static java.io.File dir(android.content.Context c) { return c.getFilesDir(); } }',
    'dev/peanuts/app/FixFinder': 'class FixFinder { static class Fix {} }',
    'dev/peanuts/app/FixOffer': '''import java.util.Map; class FixOffer { static FixFinder.Fix find(android.content.Context c, LogDigest.Verdict v, Map<String, String> rec) { return null; }
    static void add(android.content.Context c, android.app.AlertDialog.Builder b, FixFinder.Fix f, Map<String, String> rec) {} }''',
    'dev/peanuts/app/SiteLink': 'class SiteLink { static boolean on() { return false; } static String uidFor(android.content.Context c, String id) { return null; } }',
    'dev/peanuts/app/SiteSend': '''class SiteSend { static class Draft { String uid, titleId, game, kind, head, notes, logName; java.io.File log; }
    static boolean offered(String uid) { return false; } static void open(android.app.Activity a, Draft d) {} }''',
    'dev/peanuts/app/MainActivity': '''class MainActivity extends android.app.Activity {
    void onResume() { ExitWatch.resume(this); }
    void onPause() { ExitWatch.pause(); }
    void shareLog(java.io.File log, java.io.File digest) {}
    void openLink(String url) {} }''',
    'dev/peanuts/app/NoticeTest': '''
import android.Phone; import android.app.*; import java.io.File; import java.nio.charset.StandardCharsets; import java.nio.file.*;
public final class NoticeTest {
    static MainActivity launcher = new MainActivity();
    static int pid = 100;

    static void comeBack() throws Exception { launcher.onResume(); Phone.run(10000); }
    static void leave() throws Exception { launcher.onPause(); Phone.run(10000); }
    /** Android makes the launcher's screen again */
    static void madeAgain() throws Exception { launcher.onPause(); launcher.destroy(); launcher = new MainActivity(); comeBack(); }

    static void record(String text, OpenOption... how) throws Exception { Files.write(new File(Phone.files, "last-exit.txt").toPath(), text.getBytes(StandardCharsets.UTF_8), how); }
    /** A game played for 10 s in its own process, which writes its record as ExitWatch.begin, ExitWatch.log and nxlaunch.c do; then it crashes and the launcher is back */
    static void crash(String game) throws Exception {
        launcher.onPause();
        ActivityManager.RunningAppProcessInfo p = new ActivityManager.RunningAppProcessInfo();
        p.pid = ++pid; p.processName = "dev.peanuts.app:game";
        Phone.running.add(p);
        long start = 1700000000000L + Phone.now();
        Files.write(new File(Phone.files, game + ".log").toPath(), "[dm] CRASH sig=11 addr=0x0 pc=0x0 lr=0x0\\n".getBytes(StandardCharsets.UTF_8));
        record("v=1\\ntitle=0100000000010000\\nname=" + game + "\\npid=" + pid + "\\nstart=" + start + "\\nstate=running\\nlog=" + game + ".log\\n");
        Phone.run(10000);
        record("state=native\\nsig=11\\naddr=0x0\\n", StandardOpenOption.APPEND);
        Phone.running.remove(p);
        ApplicationExitInfo e = new ApplicationExitInfo();
        e.pid = pid; e.at = start + 10000;
        Phone.ends.add(0, e);
        comeBack();
    }

    /** One line: the dialog the player sees now; of the notice, the game it is about */
    static void see() {
        AlertDialog d = AlertDialog.top();
        System.out.println(d == null ? "nothing" : d.title.equals("The game stopped unexpectedly") ? "notice: " + d.message.substring(0, d.message.indexOf(':')) : d.title);
    }
    static void press(String button) { AlertDialog d = AlertDialog.top(); if (d != null) d.press(button); }   // nothing there: nothing to press

    public static void main(String[] a) throws Exception {
        Phone.packer = new File(a[0]); Phone.files = new File(a[1]);
        comeBack();
        for (int i = 2; i < a.length; i++) switch (a[i]) {
            case "see": see(); break;
            case "leave": leave(); break;
            case "come back": comeBack(); break;
            case "made again": madeAgain(); break;
            case "slow storage": Phone.slow = new java.util.concurrent.CountDownLatch(1); break;   // the digest is not done before "storage answers"
            case "storage answers": Phone.slow.countDown(); Phone.run(60000); break;
            default: if (a[i].startsWith("press ")) press(a[i].substring(6)); else crash(a[i]);
        }
    }
}''',
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'needs a JDK')
class ExitWatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory(prefix='exit_watch_')
        cls.addClassCleanup(tmp.cleanup)
        d = Path(tmp.name)
        for name, code in STUBS.items():
            f = d / 'src' / (name + '.java')
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(f'package {name.rpartition("/")[0].replace("/", ".")};\n{code}\n', encoding='utf-8')
        c = subprocess.run(['javac', '-encoding', 'UTF-8', '-proc:none', '-nowarn', '-d', str(d / 'classes'), *(str(d / 'src' / (n + '.java')) for n in STUBS), *map(str, REAL)],
                           capture_output=True, text=True)
        if c.returncode:
            raise AssertionError(c.stderr)
        cls.classes = d / 'classes'

    def seen(self, *steps):
        """What the player saw at each 'see' of these steps; a step that is none of NoticeTest's words is a game that is played and crashes"""
        with tempfile.TemporaryDirectory(prefix='exit_watch_') as d:
            r = subprocess.run(['java', '-cp', str(self.classes), 'dev.peanuts.app.NoticeTest', str(ROOT / 'packer'), d, *steps], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-4000:])
        return r.stdout.splitlines()

    def test_every_stop_is_told_once(self):
        self.assertEqual(self.seen('One', 'see', 'press OK', 'leave', 'come back', 'see', 'Two', 'see'), ['notice: One', 'nothing', 'notice: Two'])

    def test_stops_after_the_screen_was_made_again_under_the_notice(self):
        """The notice goes with its screen, and the stops of the games played after it are told"""
        self.assertEqual(self.seen('One', 'see', 'made again', 'see', 'Two', 'see', 'press OK', 'Three', 'see', 'press OK', 'Four', 'see'),
                         ['notice: One', 'nothing', 'notice: Two', 'notice: Three', 'notice: Four'])

    def test_stops_after_the_screen_was_made_again_under_what_it_means(self):
        self.assertEqual(self.seen('One', 'press What it means', 'leave', 'see', 'made again', 'see', 'Two', 'see'), ['What it means', 'nothing', 'notice: Two'])

    def test_the_screen_is_made_again_before_the_notice_shows(self):
        """While the log is read there is no notice yet: the new screen tells the stop by itself, not only after the player left it and came back"""
        self.assertEqual(self.seen('slow storage', 'One', 'see', 'made again', 'see', 'storage answers', 'see', 'press OK', 'leave', 'come back', 'see'),
                         ['nothing', 'nothing', 'notice: One', 'nothing'])

    def test_a_notice_on_the_screen_stays(self):
        """One at a time: a stop while the notice of another shows (a game a frontend started) is told once that one is answered and the launcher comes back"""
        self.assertEqual(self.seen('One', 'Two', 'see', 'leave', 'come back', 'see', 'press OK', 'leave', 'come back', 'see'), ['notice: One', 'notice: One', 'notice: Two'])


if __name__ == '__main__':
    unittest.main()
