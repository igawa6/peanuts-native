"""Home's "Allow file access", against the sources: a row over the tabs' line, in its place, so nothing on Home moves (on a wide screen it covers
Continue too). It was a card with a heading, a paragraph and a large button above the games, which pushed them half off a landscape screen. When it
shows stays as it was: no All files access, and a game outside the app's storage or no game yet.

And what follows when the player allows it (Allowed, on the JVM, skipped without a JDK): the scan before saw no game, so the app reads the folders again."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

UP = Path(__file__).resolve().parents[1] / 'app/src/main/java/dev/peanuts/app'
UI = Path(__file__).resolve().parents[1] / 'app/src/main/java/dev/peanuts/ui'


class AccessRow(unittest.TestCase):
    def setUp(self):
        self.main = (UP / 'MainActivity.java').read_text(encoding='utf-8')
        self.lib = (UI / 'Library.java').read_text(encoding='utf-8')

    def test_when_it_shows(self):
        self.assertNotIn('accessCard', self.main, "Home's card is gone")
        self.assertIn('if (gameBox != null) dev.peanuts.ui.Library.accessNeeded(this, !Environment.isExternalStorageManager() && listNeedsAccess());', self.main)
        need = self.lib[self.lib.index('public static void accessNeeded('):self.lib.index('public static void accessNeeded(') + 400]
        self.assertIn('if (need == accessNeeded) return;', need)
        self.assertIn('current.shown = null; current.render();', need, 'a change draws Home again, past the signature that keeps it')

    def test_over_the_tabs(self):
        self.assertIn('PUi.add(box, accessNeeded ? underAccess(chips, PUi.dp(a, 4)) : chips, 0, clp);', self.lib)
        self.assertIn('PUi.add(box, accessNeeded ? underAccess(line, PUi.dp(a, 4)) : line, 0, clp);', self.lib, 'the tabs with Continue beside them')
        self.assertIn('PUi.add(box, accessNeeded ? underAccess(line, 0) : line, 0);', self.lib, 'Continue alone')
        self.assertIn('if (accessNeeded && goOn == null && chipRow.getChildCount() == 0) PUi.add(box, accessRow(), 0);', self.lib, 'no line: the row is the first')
        under = self.lib[self.lib.index('private View underAccess('):self.lib.index('/** Continue on a phone held upright')]
        self.assertIn('line.setVisibility(View.INVISIBLE);', under, 'the line keeps its height, without taps, focus or TalkBack')
        self.assertIn('new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);', under, 'the row fills the line')

    def test_the_row(self):
        row = self.lib[self.lib.index('private View accessRow() {'):self.lib.index('private View underAccess(')]
        self.assertIn('c.setOnClickListener(Haptics.on(Haptics.Word.TICK, v -> LibrarySettings.openAccessSettings(a)));', row, 'the whole row is Allow')
        self.assertIn('c.setFocusable(true);', row, 'a controller reaches it')
        self.assertIn('track(c, "access", null);', row)
        self.assertIn('Icons.get(a, "lock"', row)
        self.assertIn('if (icon != null) {', row, 'a build without the Peanuts icons gets no empty slot')
        self.assertIn('if (widthDp() >= 600) {', row, 'what the access is for only where it fits beside the words')
        self.assertNotIn('PUi.button(', row, 'no 48 dp button: the row is no taller than the tabs it covers')


# What stands around the methods cut out of the app ({{name}}: where they go): Android's switch, a main thread that is a queue, a folder with two games that
# LibraryScanner sees only with the access, as on a phone, and empty stand-ins for the rest of what the methods call.
JAVA = {
    'android/app/Activity': 'public class Activity { protected void onResume() {} }',
    'android/graphics/Bitmap': 'public class Bitmap {}',
    'android/graphics/BitmapFactory': 'public class BitmapFactory { public static Bitmap decodeFile(String p) { return null; } }',
    'android/os/Environment': 'public class Environment { public static volatile boolean access; public static boolean isExternalStorageManager() { return access; } }',
    'dev/peanuts/PeanutsPrefs': '''public class PeanutsPrefs {
    public static String dir; public static String gameDir(Activity a) { return dir; }
    public static String firmwareDir(Activity a) { return null; } public static boolean hasFonts(Activity a) { return false; }
}''',
    'dev/peanuts/ctl/Ctl': 'public class Ctl { public static void libraryChanged() {} }',
    'dev/peanuts/folders/FolderKind': 'public class FolderKind { public static class Hooks { public void resumed(Activity a) {} } public final Hooks hooks = new Hooks(); }',
    'dev/peanuts/folders/FolderKinds': 'public class FolderKinds { public static final List<FolderKind> ALL = Collections.singletonList(new FolderKind()); }',
    'dev/peanuts/launch/FrontendFolder': 'public class FrontendFolder { public static void changed(Activity a) {} }',
    'dev/peanuts/play/PlayMode': 'public class PlayMode { public static void renew(Activity a) {} }',
    'dev/peanuts/app/MainActivity': '''public class MainActivity extends Activity {
    static class Game { static List<Game> load(Activity a) { return new ArrayList<>(); } }
    static class Bananas { void setRunning(boolean on) {} }
    static class Ondevice { static void resume(Activity a) {} }
    static class Updater { static void resume(Activity a) {} }
    static class ExitWatch { static void resume(Activity a) {} }
    final List<Game> games = new ArrayList<>(); final Bananas bananas = new Bananas(); boolean resumed;
    public Object gameBox = "Home";   // null while Settings shows
    void refresh() {} void awake() {} void refreshSettings() {} void updateTick() {} boolean listNeedsAccess() { return true; }
    public void back() { onResume(); }
{{onResume}}{{onResumeViews}}}''',
    'dev/peanuts/ui/SettingsPage': 'public class SettingsPage { public static void glancesNow() {} }',
    'dev/peanuts/ui/BottomScreen': 'class BottomScreen { static void icon(String id, Bitmap b) {} }',
    'dev/peanuts/ui/Motion': 'class Motion { static void cover(Object tile, Bitmap b) {} }',
    'dev/peanuts/ui/PackImportUi': 'class PackImportUi { static void scanned(Activity a) {} }',
    'dev/peanuts/ui/GamePictures': 'class GamePictures { static void sync(Activity a, List<LibraryScanner.Title> t, List<Upstream.Entry> l) {} }',
    'dev/peanuts/ui/GameEnv': 'class GameEnv { static void ensureDefaults(Activity a, String id) {} static void ensureBuildId(Activity a, String id, File f) {} }',
    'dev/peanuts/ui/CompanionPort': 'class CompanionPort { static class Item {} static void resetNames() {} static List<Item> fetch() { return new ArrayList<>(); } }',
    'dev/peanuts/ui/Upstream': '''class Upstream {
    static class Entry {} static List<Entry> games(Activity a) { return new ArrayList<>(); } static void addToList(Activity a, File f, File pack, String id, String name) {}
}''',
    'dev/peanuts/ui/LibraryScanner': '''class LibraryScanner {
    enum Status { READY, BUILD }
    static class Title { String titleId, name; File launch, packDir; Status status = Status.BUILD; }
    static File folder; static volatile int scans; static volatile CountDownLatch hold = new CountDownLatch(0);
    LibraryScanner(Activity a) {}
    List<Title> scan() {
        File[] in = Environment.isExternalStorageManager() ? folder.listFiles() : new File[0];
        scans++;
        try { hold.await(); } catch (InterruptedException e) { throw new AssertionError(e); }
        List<Title> out = new ArrayList<>();
        for (File f : in) { Title t = new Title(); t.titleId = t.name = f.getName(); out.add(t); }
        return out;
    }
    static void keep(Activity a, Title t) {} static File icon(Activity a, Title t) { return null; }
}''',
    'dev/peanuts/ui/SetupPage': '''class SetupPage {
    static class LinearLayout { Object getParent() { return this; } }
    static Activity owner; static LinearLayout root = new LinearLayout(); static boolean drawnWithAccess;   // owner: whose Home shows the setup
    static boolean needed(Activity a) { return true; } static void chrome(LinearLayout l, boolean show) {}
{{setup}}}''',
    'dev/peanuts/ui/LibraryFolders': '''class LibraryFolders {
    static void added(Activity a) { changed(a); } static void refresh(Activity a) {}
{{folders}}{{foldersChanged}}}''',
    'dev/peanuts/ui/LibrarySettings': '''public class LibrarySettings {
    static String fontsState; static void refreshRows() {} static void scanned() {} static void extractFonts(Activity a, String p, Runnable r) {}
{{firmware}}{{settings}}}''',
    'dev/peanuts/ui/Library': '''public class Library {
    static class Box { boolean isAttachedToWindow() { return false; } }
    static class TextView {} static class Main { void post(Runnable r) { QUEUE.add(r); } }
    static final Queue<Runnable> QUEUE = new ConcurrentLinkedQueue<>(); static final Main UI = new Main();
    static Library current; static List<LibraryScanner.Title> lastTitles = new ArrayList<>(); static List<CompanionPort.Item> catalog; static boolean catalogFetched, everScanned;
    static final Map<String, Bitmap> icons = new HashMap<>(); static final Set<String> listed = new HashSet<>(); static final Map<String, Long> missingSince = new HashMap<>(); static int gen;
    final Activity a; Box box = new Box(); Object shown; Runnable refresh = () -> {}; List<LibraryScanner.Title> titles = lastTitles; boolean everScannedHere;
    final Map<String, TextView> tiles = new HashMap<>(); final Map<String, Boolean> companions = new HashMap<>();
    Library(Activity a) { this.a = a; } void start() { scan(); }
    void render() { SetupPage.drawnWithAccess = Environment.isExternalStorageManager(); }   // as SetupPage.fill does, which the real one calls while the setup shows
    void kits() {} static void handToRooms(List<LibraryScanner.Title> t) {} static boolean staleGames(List<Upstream.Entry> l, Activity a) { return false; }
    static boolean listedIn(List<Upstream.Entry> l, LibraryScanner.Title t) { return false; } static void removeEntry(Activity a, String dir) {}
    static List<String> staleMovedDirs(List<Upstream.Entry> l, String id, String dir, Predicate<String> p) { return new ArrayList<>(); }
    static boolean pickedNupStandIn(Activity a, String p) { return false; }
{{fields}}{{access}}{{rescan}}{{scan}}}''',
    'dev/peanuts/ui/Run': '''public class Run {
    static int before;
    /** The main thread's work and the scans until nothing is left of either, then how many games Home has and how many scans that took */
    static void say(String what) throws Exception {
        for (boolean more = true; more; ) {
            more = false;
            for (Thread t : Thread.getAllStackTraces().keySet()) if (t.getName().equals("peanuts-scan")) { t.join(); more = true; }
            for (Runnable r; (r = Library.QUEUE.poll()) != null; more = true) r.run();
        }
        System.out.println(what + ": games " + Library.current.titles.size() + ", scans " + (LibraryScanner.scans - before));
        before = LibraryScanner.scans;
    }
    public static void main(String[] x) throws Exception {
        dev.peanuts.app.MainActivity a = new dev.peanuts.app.MainActivity();
        LibraryScanner.folder = new File(x[1]);
        Library.current = new Library(a);
        Environment.access = x[0].equals("access all along");
        if (x[0].equals("scan still runs")) LibraryScanner.hold = new CountDownLatch(1);
        boolean setup = x[0].startsWith("setup"), none = x[0].equals("setup, no folder yet"), add = x[0].equals("settings") || setup && !none;
        if (setup) SetupPage.owner = a;
        if (!none) PeanutsPrefs.dir = x[1];
        if (!setup && !add) { Library.current.start(); while (LibraryScanner.scans == 0) Thread.sleep(1); }   // the app's start with a folder from before (Library.fill)
        a.back();   // the start's own onResume
        if (x[0].equals("settings")) a.gameBox = null;
        if (add) LibraryFolders.added(a);   // Settings, Library, Add folder, or the setup in Home's place
        if (LibraryScanner.hold.getCount() == 0) { say("before"); a.back(); say("back, as before"); }
        Environment.access = true;
        a.back();
        LibraryScanner.hold.countDown();
        say("back, allowed");
        for (int i = 0; i < 5; i++) a.back();
        say("back 5 times more");
        if (!none) { Library.rescan(a); say("Rescan"); }
    }
}''',
}
IMPORTS = ['java.io.File', 'java.util.*', 'java.util.concurrent.*', 'java.util.function.*', 'android.app.*', 'android.graphics.*', 'android.os.*']


def cut(src, first, last=None):
    """The source from the line with first to the end of the method last (of first when it is one)"""
    end = src.index('\n    }\n', src.index(last or first)) + len('\n    }\n')
    return src[src.rindex('\n', 0, src.index(first)) + 1:end]


def line(src, text): return next(x for x in src.split('\n') if text in x) + '\n'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Allowed(unittest.TestCase):
    """The app's own code from MainActivity.onResume to the scan, cut out of the sources and run: back from Android's page with the access, Home has the two
    games of the folder after one scan, and no later return reads the folders again"""
    @classmethod
    def setUpClass(cls):
        main = (UP / 'MainActivity.java').read_text(encoding='utf-8')
        lib, settings, folders, setup = ((UI / f'{n}.java').read_text(encoding='utf-8') for n in ('Library', 'LibrarySettings', 'LibraryFolders', 'SetupPage'))
        cuts = {
            'onResume': cut(main, 'protected void onResume() {'), 'onResumeViews': cut(main, 'private void onResumeViews() {'),
            'settings': cut(settings, 'public static void resume(Activity a) {'),
            'firmware': cut(settings, 'private static String firmwareTried;', 'private static void firmwareAfterAccess(Activity a) {'),
            'folders': line(folders, 'static void resumed(Activity a) {'), 'foldersChanged': cut(folders, 'private static void changed(Activity a) {'),
            'setup': cut(setup, 'static void resumed(Activity a) {'),
            'fields': line(lib, ' boolean scanning;') + line(lib, 'static Library of(Activity a) {'),
            'access': cut(lib, 'private static boolean accessNeeded;', 'public static void accessNeeded('),
            'rescan': cut(lib, 'static void rescan(Activity a) {', 'static void changed(Activity a) {'),
            'scan': lib[lib.index('    private void scan() {'):lib.index('    /**\n     * The lightweight half of')],
        }
        cls.tmp = tempfile.TemporaryDirectory(prefix='access_')
        d = Path(cls.tmp.name)
        for name, text in JAVA.items():
            f = d / f'src/{name}.java'
            f.parent.mkdir(parents=True, exist_ok=True)
            uses = IMPORTS + ([] if name.startswith('android') else ['dev.peanuts.*', 'dev.peanuts.folders.*'])
            f.write_text(f'package {name.rpartition("/")[0].replace("/", ".")};\n' + ''.join(f'import {u};\n' for u in uses)
                         + re.sub(r'\{\{(\w+)\}\}', lambda m: cuts[m[1]], text), encoding='utf-8')
        for g in ('One.nsp', 'Two.nsp'):
            (d / 'games').mkdir(exist_ok=True)
            (d / 'games' / g).touch()
        cls.built = subprocess.run(['javac', '-encoding', 'UTF-8', '-nowarn', '-d', str(d / 'out'), *map(str, (d / 'src').rglob('*.java'))], capture_output=True, text=True)

    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()

    AFTER = ['back 5 times more: games 2, scans 0', 'Rescan: games 2, scans 1']
    BACK = ['back, as before: games 0, scans 0', 'back, allowed: games 2, scans 1'] + AFTER

    def play(self, case, want):
        self.assertEqual(self.built.returncode, 0, self.built.stderr)
        r = subprocess.run(['java', '-cp', self.tmp.name + '/out', 'dev.peanuts.ui.Run', case, self.tmp.name + '/games'], capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.splitlines()[-len(want):], want)

    def test_a_folder_added_in_settings(self): self.play('settings', self.BACK)

    def test_a_folder_added_in_the_setup(self): self.play('setup', self.BACK)

    def test_the_setup_before_it_has_a_folder(self):
        self.play('setup, no folder yet', ['before: games 0, scans 0', 'back, as before: games 0, scans 0', 'back, allowed: games 0, scans 0', 'back 5 times more: games 0, scans 0'])

    def test_home_asks_for_the_access(self): self.play('home', ['before: games 0, scans 1'] + self.BACK)

    def test_allowed_while_the_scan_runs(self):
        """That scan ends without the games, and another follows it"""
        self.play('scan still runs', ['back, allowed: games 2, scans 2'] + self.AFTER)

    def test_no_scan_with_the_access_all_along(self):
        self.play('access all along', ['before: games 2, scans 1', 'back, as before: games 2, scans 0', 'back, allowed: games 2, scans 0'] + self.AFTER)


if __name__ == '__main__':
    unittest.main()
