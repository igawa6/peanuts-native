"""The app's own update (dev.peanuts.update, peanuts-docs/development/UPDATES.md): the download that goes on where it stopped and hands out only the release's bytes, what an
APK must be before Android's installer gets it, and the words of every failure (UpdateJvmTest on the JVM, no Android classes); the way on after an update that
failed, through the page's buttons and Settings' Check for updates (UpdatePageJvmTest, over stand-ins of Android). Skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
APP = REPO / 'app/src'
UPDATE = APP / 'main/java/dev/peanuts/update'
TEST = APP / 'jvmtest/java/dev/peanuts/update/UpdateJvmTest.java'
PAGE_TEST = APP / 'jvmtest/java/dev/peanuts/ui/UpdatePageJvmTest.java'

# What UpdatePage and Updates need around them, by package: Android's parts with their names and numbers (a view tree without drawing, a main thread that is a
# queue the test runs, everything else empty), the app's screens as plain views, and Android's installer behind Install, which answers as the test says.
STUBS = {
    'android.app': '''
public class Activity extends Context {
    public Intent started; public View content; private boolean finished; private final Intent intent = new Intent("");
    private static final Application APP = new Application();
    protected void onCreate(android.os.Bundle b) {} protected void onStart() {} protected void onStop() {}
    public boolean onKeyUp(int code, KeyEvent e) { return false; } public boolean onGenericMotionEvent(MotionEvent e) { return false; }
    public void setContentView(View v) { content = v; } public Window getWindow() { return new Window(); } public View getCurrentFocus() { return null; }
    public void startActivity(Intent i) { started = i; } public Intent getIntent() { return intent; } public Application getApplication() { return APP; }
    public Context getApplicationContext() { return APP; }
    public void finish() { finished = true; } public boolean isFinishing() { return finished; } public boolean isDestroyed() { return finished; }
}
public class Application extends Context {
    public final List<ActivityLifecycleCallbacks> callbacks = new ArrayList<>();
    public void registerActivityLifecycleCallbacks(ActivityLifecycleCallbacks c) { callbacks.add(c); }
    public interface ActivityLifecycleCallbacks {
        void onActivityCreated(Activity a, android.os.Bundle b); void onActivityStarted(Activity a); void onActivityResumed(Activity a); void onActivityPaused(Activity a);
        void onActivityStopped(Activity a); void onActivitySaveInstanceState(Activity a, android.os.Bundle b); void onActivityDestroyed(Activity a);
    }
}''',
    'android.content': '''
public class Context {
    public static final int MODE_PRIVATE = 0;
    public static File root; private static final PackageManager PM = new PackageManager(); private static final Map<String, SharedPreferences> PREFS = new HashMap<>();
    public Context getApplicationContext() { return this; } public PackageManager getPackageManager() { return PM; } public String getPackageName() { return "app"; }
    public File getCacheDir() { return new File(root, "cache"); } public File getFilesDir() { return new File(root, "files"); }
    public SharedPreferences getSharedPreferences(String n, int mode) { return PREFS.computeIfAbsent(n, k -> new SharedPreferences()); }
    public <T> T getSystemService(Class<T> c) { return c.cast(new android.net.ConnectivityManager()); }
    public android.content.res.Resources getResources() { return new android.content.res.Resources(); }
    public void startActivity(Intent i) {}
}
public class SharedPreferences {
    private final Map<String, String> m = new HashMap<>();
    public String getString(String k, String none) { return m.getOrDefault(k, none); }
    public Editor edit() { return new Editor(); }
    public class Editor { public Editor putString(String k, String v) { m.put(k, v); return this; } public void apply() {} }
}
public class Intent {
    public static final String ACTION_VIEW = "view"; public Class<?> of;
    public Intent(String action) {} public Intent(String action, android.net.Uri u) {} public Intent(Context c, Class<?> of) { this.of = of; }
    public Intent putExtra(String k, boolean v) { return this; } public Intent putExtra(String k, String v) { return this; }
    public boolean getBooleanExtra(String k, boolean none) { return none; }
}''',
    'android.content.pm': 'public class PackageManager { public boolean installs = true; public boolean canRequestPackageInstalls() { return installs; } public Intent getLaunchIntentForPackage(String p) { return null; } }',
    'android.content.res': '''
public class Resources { public Configuration getConfiguration() { return new Configuration(); } public android.util.DisplayMetrics getDisplayMetrics() { return new android.util.DisplayMetrics(); } }
public class Configuration { public int screenWidthDp = 411; }''',
    'android.graphics': '''
public class Bitmap {}
public class Insets { public final int left = 0, top = 0, right = 0, bottom = 0; }''',
    'android.net': '''
public class ConnectivityManager { public static boolean metered; public Object getActiveNetwork() { return this; } public boolean isActiveNetworkMetered() { return metered; } }
public class Uri { public static Uri parse(String s) { return new Uri(); } public static String encode(String s) { return s; } }''',
    'android.os': '''
public class Bundle {}
public class Handler { public Handler(Looper l) {} public boolean post(Runnable r) { return Looper.QUEUE.add(r); } }
public class Looper {
    static final java.util.concurrent.LinkedBlockingQueue<Runnable> QUEUE = new java.util.concurrent.LinkedBlockingQueue<>();
    public static Looper getMainLooper() { return new Looper(); }
    /** The main thread's work, one after another, until it is so */
    public static void run(java.util.function.BooleanSupplier until, java.util.function.Supplier<String> what) {
        long end = System.nanoTime() + 60_000_000_000L;
        while (!until.getAsBoolean()) {
            if (System.nanoTime() > end) throw new AssertionError(what.get());
            try { Runnable r = QUEUE.poll(20, java.util.concurrent.TimeUnit.MILLISECONDS); if (r != null) r.run(); } catch (InterruptedException e) { throw new AssertionError(e); }
        }
    }
}
public class SystemClock { public static long elapsedRealtime() { return System.nanoTime() / 1_000_000; } }''',
    'android.provider': 'public class Settings { public static final String ACTION_MANAGE_UNKNOWN_APP_SOURCES = "sources", ACTION_INTERNAL_STORAGE_SETTINGS = "storage"; }',
    'android.util': '''
public class Log {
    public static int i(String t, String m) { return 0; } public static int w(String t, String m) { return 0; }
    public static int e(String t, String m, Throwable x) { throw new AssertionError(m, x); }
}
public class DisplayMetrics { public int widthPixels = 411; }''',
    'android.view': '''
public class View {
    public static final int VISIBLE = 0, GONE = 8, SCROLLBARS_OUTSIDE_OVERLAY = 0, IMPORTANT_FOR_ACCESSIBILITY_YES = 1, IMPORTANT_FOR_ACCESSIBILITY_NO = 2;
    public interface OnClickListener { void onClick(View v); }
    public interface OnApplyWindowInsetsListener { WindowInsets onApplyWindowInsets(View v, WindowInsets in); }
    ViewGroup parent; public OnClickListener click;
    public View(Context c) {}
    public ViewGroup getParent() { return parent; } public boolean performClick() { click.onClick(this); return true; }
    public boolean post(Runnable r) { return new android.os.Handler(null).post(r); } public void postOnAnimation(Runnable r) {}
    public void setVisibility(int v) {} public void setPadding(int l, int t, int r, int b) {} public void setBackgroundColor(int c) {} public void setFocusable(boolean on) {}
    public void setFocusedByDefault(boolean on) {} public boolean requestFocus() { return true; } public boolean isInTouchMode() { return true; }
    public void setScrollBarStyle(int s) {} public void scrollBy(int x, int y) {} public void requestApplyInsets() {}
    public void setOnApplyWindowInsetsListener(OnApplyWindowInsetsListener l) {}
    public void announceForAccessibility(CharSequence s) {} public void setAccessibilityHeading(boolean on) {} public void setImportantForAccessibility(int i) {}
}
public class ViewGroup extends View {
    public static class LayoutParams { public static final int MATCH_PARENT = -1, WRAP_CONTENT = -2; }
    private final List<View> in = new ArrayList<>();
    public ViewGroup(Context c) { super(c); }
    public void addView(View v) { in.add(v); v.parent = this; } public void addView(View v, LayoutParams p) { addView(v); }
    public void removeAllViews() { in.clear(); } public int getChildCount() { return in.size(); } public View getChildAt(int i) { return in.get(i); }
    public void setClipToPadding(boolean on) {}
}
public class Window { public void setDecorFitsSystemWindows(boolean on) {} public View getDecorView() { return new View(null); } }
public class WindowInsets { public static class Type { public static int systemBars() { return 1; } public static int displayCutout() { return 2; } } public android.graphics.Insets getInsets(int t) { return new android.graphics.Insets(); } }
public class InputDevice { public static final int SOURCE_JOYSTICK = 1; }
public class KeyEvent { public static final int KEYCODE_BUTTON_B = 97; }
public class MotionEvent { public static final int ACTION_MOVE = 2, AXIS_RZ = 14; public boolean isFromSource(int s) { return false; } public int getActionMasked() { return 0; } public float getAxisValue(int a) { return 0; } }''',
    'android.widget': '''
public class FrameLayout extends ViewGroup { public FrameLayout(Context c) { super(c); } public static class LayoutParams extends ViewGroup.LayoutParams { public LayoutParams(int w, int h) {} } }
public class LinearLayout extends ViewGroup {
    public static final int HORIZONTAL = 0, VERTICAL = 1;
    public LinearLayout(Context c) { super(c); } public void setOrientation(int o) {}
    public static class LayoutParams extends ViewGroup.LayoutParams { public int topMargin, leftMargin; public LayoutParams(int w, int h) {} public LayoutParams(int w, int h, float weight) {} }
}
public class ScrollView extends FrameLayout { public ScrollView(Context c) { super(c); } public void setFillViewport(boolean on) {} }
public class ProgressBar extends View { public ProgressBar(Context c) { super(c); } public void setMax(int m) {} public void setProgress(int p) {} public void setIndeterminate(boolean on) {} }
public class TextView extends View { private CharSequence text = ""; public TextView(Context c) { super(c); } public void setText(CharSequence s) { text = s; } public CharSequence getText() { return text; } }
public class Button extends TextView { public Button(Context c) { super(c); } }
public class Toast { public static final int LENGTH_LONG = 1; public static Toast makeText(Context c, CharSequence s, int l) { throw new AssertionError(s); } public void show() {} }''',
    'dev.peanuts': 'public class PeanutsPrefs { public static boolean betaUpdates(Context c) { return true; } public static boolean setupDone(Context c) { return true; } }',
    'dev.peanuts.app': '''
public class BuildConfig { public static final boolean NX_RELEASE = false; public static final String VERSION_NAME = "1.0.0"; }
public class PeanutBackgroundView extends View { public PeanutBackgroundView(Context c) { super(c); } }
public class R { public static class color { public static final int pn_bg = 1, pn_card_stroke = 2, pn_warn_tint = 3, pn_text = 4; } }''',
    'dev.peanuts.build': '''
public class BuildPipeline { public static final String OPEN_BUILDS = "builds"; }
public class ReuseCheck { public static boolean gameRunning(Context c) { return false; } }''',
    'dev.peanuts.update': '''
public class Install {   // the check is ApkCheck's own rule on what the test says the file is; an answer comes when the test gives one
    public interface Told { void ask(Intent confirm); void done(); void failed(Problem p); }
    public static final ApkCheck.Facts OWN = new ApkCheck.Facts("app", 1, java.util.Collections.singleton("key"));
    public static volatile ApkCheck.Facts apk = OWN; public static volatile Told told;
    static void free(Context c) throws Problem {} static void abandon(Context c) {}
    static void check(Context c, File f) throws Problem { ApkCheck.check(apk, OWN); }
    static void commit(Context c, File f, String sha256, Told t) throws Problem { told = t; }
}''',
    'dev.peanuts.ui': '''
public class PUi {
    public enum Kind { PRIMARY, TONAL } static final int SECTION_GAP = 24;
    static int col(Context c, int res) { return res; } static int dp(Context c, float v) { return Math.round(v); }
    static TextView text(Context c, CharSequence s, float sp, int col, int weight) { TextView t = new TextView(c); t.setText(s); return t; }
    static TextView section(Context c, CharSequence s) { return text(c, s, 0, 0, 0); } static TextView heading(Context c, CharSequence s) { return text(c, s, 0, 0, 0); }
    static TextView body(Context c, CharSequence s) { return text(c, s, 0, 0, 0); } static TextView small(Context c, CharSequence s) { return text(c, s, 0, 0, 0); }
    static LinearLayout card(Context c) { return new LinearLayout(c); } static LinearLayout inner(Context c, int res) { return card(c); } static LinearLayout row(Context c) { return card(c); }
    static LinearLayout header(Context c, View back, CharSequence title, CharSequence sub, View end) { return card(c); } static View back(Context c, View.OnClickListener l) { return new View(c); }
    static void add(LinearLayout to, View v, int gap) { to.addView(v); } static void add(LinearLayout to, View v, int gap, LinearLayout.LayoutParams p) { to.addView(v); }
    static LinearLayout.LayoutParams fill() { return new LinearLayout.LayoutParams(-1, -2); } static LinearLayout.LayoutParams wrap() { return fill(); } static LinearLayout.LayoutParams weight() { return fill(); }
    static CharSequence joined(CharSequence... p) { return String.join(" ", p); }
    static Button button(Context c, CharSequence s, Kind k, View.OnClickListener l) { Button b = new Button(c); b.setText(s); b.click = l; return b; }
}
class Strip { static ProgressBar card(Context c) { return new ProgressBar(c); } }
class SettingsPage { static final int PAGE_DP = 900; static View firstClickable(View v) { return null; } }
class Haptics { enum Word { CLICK } static View.OnClickListener on(Word w, View.OnClickListener l) { return l; } }
class Popups { static void success(android.app.Activity a, String s, String key) {} }
class BottomScreen { static class Explain { String icon, title, place, text; CharSequence value; Object key; List<String[]> keys; } static void pageExplain(Explain e) {} }
class ReleaseView { static void fill(android.app.Activity a, LinearLayout into, List<GitHubText.Block> b, dev.peanuts.update.Updates.Source s) {} }''',
}
STUB_IMPORTS = ''.join(f'import {p};\n' for p in ('java.io.File', 'java.util.*', 'android.content.*', 'android.content.pm.*', 'android.view.*', 'android.widget.*'))


def stubs(d):
    """STUBS as source files under d, one for each class"""
    out = []
    for pkg, text in STUBS.items():
        for part in re.split(r'\n(?=(?:public )?class )', text.strip()):
            name = re.search(r'\bclass (\w+)', part).group(1)
            f = Path(d, *pkg.split('.'), f'{name}.java')
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(f'package {pkg};\n{STUB_IMPORTS}{part}\n', encoding='utf-8')
            out.append(str(f))
    return out


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory(prefix='appupdate_') as t:
            c = subprocess.run(['javac', '-encoding', 'UTF-8', '-Xlint:all', '-Werror', '-d', t] + [str(UPDATE / f'{n}.java') for n in ('Problem', 'ApkDownload', 'ApkCheck', 'HttpWeb', 'Shown')]
                               + [str(TEST)], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            r = subprocess.run(['java', '-Djava.io.tmpdir=' + t, '-cp', t, 'dev.peanuts.update.UpdateJvmTest'], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r'^ok \d+')


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Page(unittest.TestCase):
    """The real UpdatePage, Updates and ApkDownload; a failure is made the way it comes (a file that is gone, one of another signer, Android's answer)"""
    RUNNING = ('GONE', 'NO_CHECKSUM', 'TOO_BIG', 'OTHER_APP', 'OTHER_SIGNER', 'OLDER', 'ANDROID')   # as it downloads, or by the file's check
    ANDROID = ('OTHER_SIGNER@android', 'OLDER@android', 'ANDROID@android', 'CONFLICT@android')   # Android's answer
    OVER = RUNNING + ANDROID

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='updatepage_')
        d = cls.tmp.name
        real = [UPDATE / f'{n}.java' for n in ('Updates', 'Problem', 'Offer', 'ApkDownload', 'ApkCheck', 'HttpWeb', 'Shown', 'TestRelease')] + [APP / f'main/java/dev/peanuts/ui/{n}.java' for n in ('UpdatePage', 'GitHubText')]
        cls.built = subprocess.run(['javac', '-encoding', 'UTF-8', '-nowarn', '-d', d + '/out', *map(str, real), str(PAGE_TEST), *stubs(d + '/src')], capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    def play(self, *cases):
        self.assertEqual(self.built.returncode, 0, self.built.stderr)
        with tempfile.TemporaryDirectory(dir=self.tmp.name) as work:
            r = subprocess.run(['java', '-cp', self.tmp.name + '/out', 'dev.peanuts.ui.UpdatePageJvmTest', work, *cases], capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r'^ok \d+')

    def test_every_lasting_failure_is_tried(self):
        """The cases are all the failures whose step is the release page, so a new one is not forgotten (BLOCKED keeps Install)"""
        page = set(re.findall(r'^ +([A-Z_]+)\(.*Next\.PAGE\)[,;]$', read(UPDATE / 'Problem.java'), re.M))
        self.assertEqual({c.split('@')[0] for c in self.OVER} | {'BLOCKED'}, page)

    def test_the_page_checks_again(self):
        """An update that ended for good: the page's Check again finds the next release, and that one downloads and goes to Android"""
        self.play(*('page:' + c for c in self.OVER))

    def test_settings_checks_again(self):
        """Settings, App, Check for updates asks too"""
        self.play(*('settings:' + c for c in self.OVER))

    def test_a_part_is_kept(self):
        """The part of a download whose file was gone stays, and goes on when the file is back; no check while it runs, is paused, or Android asks"""
        self.play('partial')

    def test_the_check_after_it(self):
        self.play('offline', 'whole')

    def test_a_failure_with_a_way_on_stays(self):
        """A check could take away what the player can still do without one: Install, Download now, Android's settings"""
        self.play(*('stays:' + c for c in ('BLOCKED@android', 'ABORTED@android', 'NOT_ALLOWED', 'METERED')))


def read(p): return p.read_text(encoding='utf-8')


class Wiring(unittest.TestCase):
    UPDATER = APP / 'main/java/dev/peanuts/app/Updater.java'
    UI = APP / 'main/java/dev/peanuts/ui'

    def test_the_release_takes_no_test_source(self):
        """update.txt and a release in a folder name where an update comes from: never in the release"""
        self.assertIn('if (BuildConfig.NX_RELEASE) return m;', read(self.UPDATER))
        self.assertIn('on = BuildConfig.NX_RELEASE || !o.containsKey("dir") ? null', read(UPDATE / 'TestRelease.java'))
        self.assertIn('if (BuildConfig.NX_RELEASE) return true;', read(self.UI / 'UpdatePage.java'))
        self.assertIn('!BuildConfig.NX_RELEASE', [l for l in read(APP / 'main/java/dev/peanuts/app/MainActivity.java').splitlines() if 'release_page_sample' in l][0])
        self.assertIn('HttpWeb() { this("https"); }', read(UPDATE / 'HttpWeb.java'))
        self.assertIn('new HttpWeb(),', read(UPDATE / 'Updates.java'), 'the app asks over https')

    def test_pictures_follow_github_only(self):
        self.assertIn('allowedImageRedirect(hop == 0 ? null : url, cur, source)', read(APP / 'main/java/dev/peanuts/app/ReleaseImages.java'))

    def test_hooks(self):
        u = read(self.UPDATER)
        for call in ('UpdatePage.onStart(a, peanuts(a), checks(a))', 'UpdatePage.checkNow(a, peanuts(a))', 'UpdatePage.sample(a, offer(u), peanuts(a))', 'Updates.listAnswer(c)'):
            line = [l for l in u.splitlines() if call in l]
            self.assertEqual(len(line), 1, call)
        self.assertRegex(read(APP / 'main/AndroidManifest.xml'), r'<activity android:name="dev\.peanuts\.ui\.UpdatePage"[^\n]*android:exported="false"')
        self.assertIn('UpdatePage.class.getName()', read(self.UI / 'AppScreens.java'), 'the second screen stays with the page')

    def test_install_asks_and_hashes(self):
        """Android's own question always; the bytes the installer gets are hashed as they are written, and nothing runs that the install would end"""
        i = read(UPDATE / 'Install.java')
        self.assertIn('setRequireUserAction(PackageInstaller.SessionParams.USER_ACTION_REQUIRED)', i)
        self.assertLess(i.index('if (!got.equals(sha256)) throw'), i.index('s.commit('))
        for what in ('ReuseCheck.gameRunning(c)', 'BuildPipeline.running() != 0', 'ModBuildPipeline.running() != 0'):
            self.assertIn(what, i)
        up = read(UPDATE / 'Updates.java')
        body = up[up.index('public static void install(Activity a)'):]
        self.assertLess(body.index('Install.free(app)'), body.index('Install.commit('))
        self.assertLess(body.index('Install.check(app, apk)'), body.index('Install.commit('))
        self.assertIn('if (resumed && !gone(a)) Updates.ask(a); else waiting = true;', up, 'the question waits for the app to be in front')

    def test_every_next_step_has_its_button(self):
        p, page = read(UPDATE / 'Problem.java'), read(self.UI / 'UpdatePage.java')
        for step in ('AGAIN', 'PAGE', 'STORAGE', 'ANYWAY'):
            self.assertIn(f'Next.{step})', p)
            self.assertIn(f'case {step}:', page)


if __name__ == '__main__':
    unittest.main()
