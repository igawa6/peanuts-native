"""Home's list after a scan of the game folders (dev.peanuts.ui.Library): what a scan was asked for, and what it found, is not lost. A scan that is asked for
while another runs follows it (a build ends, or the keys come, after the running scan passed that game), and a scan's games go to the screen that shows when it
ends (Android makes the launcher's screen again for the dark mode, the font size or a fold).

Real code, cut out of Library.java at test time: the scan with its two ends, changed and both rescan, the build card's listener, rows, the classes and fields
they use, and fill without its calls into other classes (offers, watchers), which have no part in this. The rest is a stand-in: the folder walk
(LibraryScanner), which takes the folders as they are when it starts and can be held there, the main thread's queue, Home's drawing (the names and states of
the real rows) and the app's other parts. Each case runs in a fresh copy of the classes, as in a fresh process. Skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

JAVA = Path(__file__).resolve().parents[1] / 'app/src/main/java/dev/peanuts'
LIBRARY = JAVA / 'ui/Library.java'

FIELDS = ('current', 'lastTitles', 'catalog', 'catalogFetched', 'icons', 'listed', 'hiddenUnmounted', 'missingSince', 'build', 'canon', 'a', 'box', 'games', 'ondeviceCard',
          'shows', 'card', 'manage', 'refresh', 'titles', 'scanning', 'companions', 'tiles', 'showHidden', 'everScannedHere', 'staleTimerStarted', 'queueWatched')

STUBS = {
    'dev/peanuts/ctl/Ctl.java': 'package dev.peanuts.ctl; public class Ctl { public static void libraryChanged() {} }',
    'dev/peanuts/launch/FrontendFolder.java': 'package dev.peanuts.launch; public class FrontendFolder { public static void changed(Object a) {} }',
    'dev/peanuts/build/NspDirect.java': '''package dev.peanuts.build;
public class NspDirect { public static boolean isDirect(java.io.File f) { return false; } public static java.util.List<String> missingFiles(java.io.File f) { return java.util.List.of(); } }''',
    'dev/peanuts/launch/PlayLedger.java': 'package dev.peanuts.launch; public class PlayLedger { public static class Entry {} }',
    'dev/peanuts/launch/PlayTime.java': 'package dev.peanuts.launch; public class PlayTime { public static java.util.Map<String, PlayLedger.Entry> all(Object c) { return java.util.Map.of(); } }',
    'android/os/SystemClock.java': 'package android.os; public class SystemClock { public static long uptimeMillis() { return 0; } }',
}

HARNESS = '''package dev.peanuts.ui;

import dev.peanuts.build.BuildListener;
import java.io.File;
import java.util.*;
import java.util.concurrent.CountDownLatch;
import java.util.function.*;

// ---- Android ----
class Context {}
class Activity extends Context {}
class View { boolean attached; boolean isAttachedToWindow() { return attached; } }
class TextView extends View { Bitmap cover; void setText(String s) {} void setTextColor(int c) {} }
class LinearLayout extends View { String home = ""; int badges; }
class Bitmap {}
class BitmapFactory { static Bitmap decodeFile(String p) { return new Bitmap(); } }
class Toast { static final int LENGTH_LONG = 1; void show() {} }
class R { static class color { static final int pn_leaf = 0; } }
/** The main thread's queue: the test's own thread runs it, in the order of posting; what is delayed waits until the test lets that time pass */
class Handler {
    private final List<Runnable> posted = new ArrayList<>(), delayed = new ArrayList<>();
    synchronized void post(Runnable r) { posted.add(r); }
    synchronized void postDelayed(Runnable r, long ms) { delayed.add(r); }
    synchronized Runnable next() { return posted.isEmpty() ? null : posted.remove(0); }
    synchronized void timePasses() { posted.addAll(delayed); delayed.clear(); }
}
/** The scan's thread, which the test waits for */
class Thread extends java.lang.Thread {
    static final List<Thread> all = Collections.synchronizedList(new ArrayList<>());
    Thread(Runnable r, String name) { super(r, name); setDaemon(true); all.add(this); }
}

// ---- The phone and the test's hold on the threads ----
class Phone {
    static final Map<String, String> folder = new TreeMap<>();   // the game folder: a game's name -> "Build needed" or "Ready"
    static final List<Game> list = new ArrayList<>();            // the app's own list of games (Game.load)
    static boolean keys = true;                                  // without prod.keys the scan cannot tell which game a file is
    static boolean scanFails, tailFails;
    static int scans, reading, most;                             // scans begun; how many read the folders now, and at most
    static int told, picks, after;                               // LibrarySettings.scanned, PackImportUi.scanned on the screen that shows, rescan's callback
    static Activity shows;
}
class Game { final String titleId, dir; Game(String id) { titleId = id; dir = "/games/" + id + ".nup"; } }
/** A point where a thread waits while the test holds it */
class Gate {
    static final Set<String> held = new HashSet<>();
    static final List<Gate> waiting = new ArrayList<>();
    final String point; final java.lang.Thread thread = java.lang.Thread.currentThread(); final CountDownLatch go = new CountDownLatch(1);
    Gate(String p) { point = p; }
    static void at(String p) {
        Gate g;
        synchronized (waiting) { if (!held.contains(p)) return; waiting.add(g = new Gate(p)); }
        try { g.go.await(); } catch (InterruptedException e) { throw new AssertionError(e); }
    }
    static void hold(String p) { synchronized (waiting) { held.add(p); } }
    /** The thread that came last goes on */
    static void last(String p) { synchronized (waiting) { for (int i = waiting.size() - 1; i >= 0; i--) if (waiting.get(i).point.equals(p)) { waiting.remove(i).go.countDown(); return; } } }
    static void open(String p) { synchronized (waiting) { held.remove(p); for (Gate g : new ArrayList<>(waiting)) if (g.point.equals(p)) { waiting.remove(g); g.go.countDown(); } } }
    static boolean waits(java.lang.Thread t) { synchronized (waiting) { for (Gate g : waiting) if (g.thread == t) return true; return false; } }
}

// ---- The app's other parts ----
class LibraryScanner {
    enum Status { READY, BUILD, NO_PROFILE }
    enum VersionState { UNKNOWN, UNSUPPORTED, FILE_GONE }
    static class Source { File file; boolean isDirect() { return false; } }
    static class Title { final String titleId, name; Source base; Status status; VersionState versionState = VersionState.UNKNOWN; File launch, packDir; boolean mine; Title(String id) { titleId = name = id; } }
    Object unplaced;
    LibraryScanner(Context c) {}
    /** The folders as they are now: what changes while this scan is held, it has passed already */
    List<Title> scan() {
        List<Title> out = new ArrayList<>();
        synchronized (Phone.class) {
            Phone.scans++; Phone.most = Math.max(Phone.most, ++Phone.reading);
            if (Phone.keys) for (Map.Entry<String, String> e : Phone.folder.entrySet()) {
                Title t = new Title(e.getKey());
                t.status = e.getValue().equals("Ready") ? Status.READY : Status.BUILD;
                if (t.status == Status.READY) { t.launch = new File(new Game(t.titleId).dir); t.packDir = new File("/games/pack"); }
                out.add(t);
            }
        }
        Gate.at("scan");
        synchronized (Phone.class) { Phone.reading--; }
        if (Phone.scanFails) throw new IllegalStateException("the scan failed");
        return out;
    }
    static void keep(Context c, Title t) {}
    static File icon(Context c, Title t) { Gate.at("icon"); return new File("/icons/" + t.titleId); }
}
class Upstream {
    static class Entry { final String titleId, name, gameDir, packDir = "/games/pack"; final long used = 0; Entry(Game g) { titleId = name = g.titleId; gameDir = g.dir; } }
    static Entry entryOf(Object g) { return new Entry((Game) g); }
    static boolean hasProfile(String id) { return true; }
    static boolean otherProgram(String a, String b, String dir) { return false; }
    static List<Entry> games(Context c) { List<Entry> l = new ArrayList<>(); synchronized (Phone.list) { for (Game g : Phone.list) l.add(new Entry(g)); } return l; }
    static boolean addToList(Context c, File game, File pack, String id, String name) { synchronized (Phone.list) { Phone.list.add(new Game(id)); } return true; }
}
class CompanionPort { static class Item {} static void resetNames() {} static List<Item> fetch() { Gate.at("catalog"); return List.of(new Item()); } }
class GameEnv { static void ensureDefaults(Context c, String id) { Gate.at("tail"); if (Phone.tailFails) throw new IllegalStateException("the tail failed"); } static void ensureBuildId(Context c, String id, File f) {} }
class GamePictures { static void sync(Context c, Object t, Object l) {} }
class PackImportUi { static void scanned(Activity a) { if (a == Phone.shows) Phone.picks++; } }
class LibrarySettings { static void scanned() { Phone.told++; } }
class PeanutsPrefs { static String gameDir(Object a) { return "/games"; } }
class BuildPipeline {
    static int running; static BuildListener listener;
    static int running() { return running; }
    static void attach(int id, BuildListener l) { listener = l; }
    static void watch(Runnable r) {}
}
class BottomScreen { static void page(Object a) {} static void icon(String id, Bitmap b) {} }
class Haptics { enum Word { DONE, REJECT } static void play(View v, Word w) {} }
class Motion { static boolean on; static boolean on() { return on; } static void pop(View v) {} static void shake(View v) {} static void cover(TextView t, Bitmap b) { t.cover = b; } }
class Toasts { static Toast makeText(Object a, String s, int l) { return new Toast(); } }
class PUi { static int col(Object a, int c) { return c; } }
class CoverMarks { static class BuildPill extends View { void percent(int p) {} void finish(Runnable r) { r.run(); } } }

final class Library {
%(fields)s
    static final Handler UI = new Handler();
    private static final int READY = 1, BUILD = 2, NO_PROFILE = 3;
    private static final long STALE_TICK_MS = 30000;
    private static final Runnable staleTick = () -> {}, queueChanged = () -> {};
    private static int gen;
    static boolean inFront;
    private static Object lastUnplaced;
    private static boolean mine(Context c, LibraryScanner.Title t, Map<String, dev.peanuts.launch.PlayLedger.Entry> played) { return false; }
    private TextView buildStatus, coverWords, factsBuild;
    CoverMarks.BuildPill coverPill;
    private View coverMark;
    private String popReady; private long popReadyAt;
    private void takeRunning() {} private void updateBuildCard(Build b, boolean x) {} private void pushBuild() {} private void kits() {}
    private View anchor() { return box; }
    private static void watch(Activity a) {} private static void preloadIcons(Activity a) {}
    private static void handToRooms(List<LibraryScanner.Title> t) {}
    private static boolean staleGames(List<Upstream.Entry> l, Activity a) { return false; }
    private static boolean pickedNupStandIn(Context c, String p) { return false; }
    private static void removeEntry(Activity a, String dir) {}
    /** Home: the real rows, each with its state, and its cover once that is read */
    private void render() {
        if (box == null) return;
        tiles.clear();
        List<String> l = new ArrayList<>();
        for (Row r : rows()) {
            TextView tile = new TextView();
            tile.cover = icons.get(r.id());
            tiles.put(r.id(), tile);
            l.add(r.name() + " " + (r.status() == READY ? "Ready" : "Build needed"));
        }
        box.home = scanning ? "Looking" : l.isEmpty() ? "No games" : String.join(", ", l);
        box.badges = catalog.size();
    }
    static boolean cover(String id) { TextView t = current.tiles.get(id); return t != null && t.cover != null; }
%(code)s
}

/** The launcher's screen (MainActivity) and what the test does to it */
class Home extends Activity {
    final LinearLayout box = new LinearLayout();
    void refresh() { Library.fill(this, box, new ArrayList<>(Phone.list), null, g -> false, g -> null, g -> {}, this::refresh); }
    static Home open() { Home h = new Home(); Phone.shows = h; h.refresh(); h.box.attached = true; return h; }
    /** Android destroys the screen and makes a new one */
    Home again() { box.attached = false; return open(); }

    /** Runs the main thread's queue until every thread has ended or is held, and nothing is left to run */
    static void settle() throws Exception {
        for (long end = System.nanoTime() + 60_000_000_000L; System.nanoTime() < end; java.lang.Thread.sleep(1)) {
            for (Runnable r; (r = Library.UI.next()) != null; ) r.run();
            boolean idle = true;
            for (Thread t : new ArrayList<>(Thread.all)) if (t.isAlive() && !Gate.waits(t)) idle = false;
            if (!idle) continue;
            Runnable r = Library.UI.next();
            if (r == null) return;
            r.run();
        }
        throw new AssertionError("the scan's threads did not end");
    }
    static void time() throws Exception { Library.UI.timePasses(); settle(); }
    void rescan() throws Exception { Library.rescan(this, () -> Phone.after++); settle(); }
    static void letGo() throws Exception { Gate.open("scan"); settle(); }

    /** A build of the game that Home shows as building; cover: its cover is on the screen, so the scan waits 400 ms for the end's animation */
    void build(String game, boolean cover) throws Exception {
        Library.build = new Library.Build(7, game, game);
        BuildPipeline.running = 7;
        refresh();
        Library.inFront = Motion.on = cover;
        if (cover) { CoverMarks.BuildPill p = new CoverMarks.BuildPill(); p.attached = true; Library.now().coverPill = p; }
        settle();
    }
    /** It ends well: its files are there, and it is in the app's list (Prepare puts it there) */
    static void built(String game) throws Exception {
        Phone.folder.put(game, "Ready"); Phone.list.add(new Game(game));
        BuildPipeline.running = 0;
        BuildPipeline.listener.done(true, "", "");
        settle();
    }

    static Home library(String... games) throws Exception {
        for (int i = 0; i < games.length; i += 2) Phone.folder.put(games[i], games[i + 1]);
        Home h = open(); settle();
        if (Phone.scans != 1) throw new AssertionError("Home's own first scan: " + Phone.scans);
        return h;
    }

    static Home run(String name) throws Exception {
        Home h;
        switch (name) {
            case "a rescan":
                h = library("Mario", "Ready"); Phone.folder.put("Zelda", "Build needed"); h.rescan(); return h;
            case "three rescans during a scan":
                h = library("Mario", "Ready"); Gate.hold("scan"); h.rescan(); Phone.folder.put("Zelda", "Build needed"); h.rescan(); h.rescan(); h.rescan(); letGo(); return h;
            case "a build ends":
                h = library("Zelda", "Build needed"); h.build("Zelda", false); built("Zelda"); return h;
            case "a build ends during a rescan":
                h = library("Zelda", "Build needed"); h.build("Zelda", false); Gate.hold("scan"); h.rescan(); built("Zelda"); letGo(); return h;
            case "a build ends during a rescan, its cover on the screen":
                h = library("Zelda", "Build needed"); h.build("Zelda", true); Gate.hold("scan"); h.rescan(); built("Zelda"); time(); letGo(); return h;
            case "the keys are picked during the first scan":
                Phone.folder.put("Zelda", "Build needed"); Phone.keys = false; Gate.hold("scan"); h = open(); settle();
                Phone.keys = true; Library.changed(h); settle(); letGo(); return h;
            case "the screen is made again during the first scan":
                Phone.folder.put("Zelda", "Build needed"); Gate.hold("scan"); h = open(); settle(); h = h.again(); settle(); letGo(); return h;
            case "the screen is made again during a rescan":
                h = library("Mario", "Ready"); Phone.folder.put("Zelda", "Build needed"); Gate.hold("scan"); h.rescan(); h = h.again(); settle(); letGo(); return h;
            case "the screen is made again during a rescan, and another was asked for":
                h = library("Mario", "Ready"); Gate.hold("scan"); h.rescan(); Phone.folder.put("Zelda", "Build needed"); h.rescan(); h = h.again(); settle(); letGo(); return h;
            case "the screen is made again between a build's end and its scan":
                h = library("Zelda", "Build needed"); h.build("Zelda", true); built("Zelda"); h = h.again(); settle(); time(); return h;
            case "the screen is made again during a rescan, asks for one itself, and is made again later":
                h = library("Mario", "Ready"); Phone.folder.put("Zelda", "Build needed"); Gate.hold("scan"); h.rescan(); h = h.again(); settle();
                Phone.folder.put("Zelda", "Ready"); h.rescan(); Gate.last("scan"); settle(); letGo(); return h.again();
            case "the screen is made again before the covers and companions are read":
                h = library("Mario", "Ready"); Phone.folder.put("Zelda", "Build needed"); Gate.hold("icon"); Gate.hold("catalog"); h.rescan(); h = h.again(); settle();
                Library.icons.remove("Mario"); Gate.open("icon"); settle(); return h;
            case "the companions come after the screen was made again":
                Phone.folder.put("Mario", "Ready"); Gate.hold("catalog"); h = open(); settle(); h = h.again(); settle(); Gate.open("catalog"); settle(); return h;
            case "a scan fails after the screen was made again":
                h = library("Mario", "Ready"); Gate.hold("scan"); h.rescan(); h = h.again(); settle(); Phone.scanFails = true; letGo(); Phone.scanFails = false;
                Phone.folder.put("Zelda", "Build needed"); h.rescan(); return h;
            case "a scan's last part fails while the next scan runs":
                h = library("Mario", "Ready", "Zelda", "Build needed"); Gate.hold("scan"); Gate.hold("tail"); h.rescan(); h.rescan(); Gate.last("scan"); settle();
                Phone.tailFails = true; Gate.open("tail"); settle(); Phone.tailFails = false;
                Phone.folder.put("Zelda", "Ready"); Phone.list.add(new Game("Zelda")); Library.changed(h); settle(); Gate.last("scan"); settle(); letGo(); return h;
            default: throw new AssertionError(name);
        }
    }
    public static void main(String[] args) throws Exception {
        Home h = run(args[0]); settle();
        System.out.println(args[0] + "|" + h.box.home + "|" + Phone.scans + "|" + Phone.most + "|" + Phone.picks + "|" + Phone.told + "|" + Phone.after + "|" + Library.cover("Zelda") + "|" + h.box.badges);
    }
}
'''

RUNNER = '''import java.net.*;
import java.nio.file.*;
/** Each case in classes of its own: Library keeps its state in statics, as long as the process lives */
public class Runner {
    public static void main(String[] a) throws Exception {
        for (int i = 1; i < a.length; i++)
            try (URLClassLoader l = new URLClassLoader(new URL[] {Path.of(a[0]).toUri().toURL()}, ClassLoader.getPlatformClassLoader())) {
                java.lang.reflect.Method m = l.loadClass("dev.peanuts.ui.Home").getMethod("main", String[].class);
                m.setAccessible(true);
                m.invoke(null, (Object) new String[] {a[i]});
            } catch (java.lang.reflect.InvocationTargetException e) { System.out.println(a[i] + "|" + e.getCause()); }
    }
}
'''


def field(src, name):
    """The declaration of a field of Library, one line"""
    m = re.search(r'^    (?:(?:private|static|final) )+[^=;(]*\b' + name + r'\b(?: = .*|;.*|, \w+;.*)$', src, re.M)
    assert m, name
    return m.group(0)


def between(src, start, end):
    i = src.index(start)
    return src[i:src.index(end, i)]


def body(src, start, end='\n    }\n'):
    i = src.index(start)
    return src[i:src.index(end, i) + len(end)]


def library(src):
    """HARNESS with the real parts of Library.java in it"""
    fill = body(src, '    @SuppressWarnings("unchecked")\n    public static <G> void fill(')
    fill = re.sub(r'^ {8}(?:box\.post\(|[A-Z]\w*\.|dev\.).*\n(?: {9,}.*\n)*', '', fill, flags=re.M)   # statements that only call another class
    code = [body(src, '    static final class Build {'), body(src, '    private Library(Activity a) {', '\n'),
            body(src, '    private BuildListener listener(int id) {', '\n    }; }\n'),
            fill,
            between(src, '    static void rescan(Activity a) { rescan(a, null); }', '    /** The game sheet of a title'),   # both rescan, drainAfterScan, changed
            between(src, '    private void scan() {', '    /**\n     * The lightweight half of'),   # with what ends it
            body(src, '    private static boolean listedIn('), body(src, '    static List<String> staleMovedDirs('),
            body(src, '    private static String canonical('), body(src, '    private static boolean samePath(', '\n'), body(src, '    static Library now() {', '\n'),
            body(src, '    private static final class Row {'), body(src, '    private List<Row> rows() {')]
    fields = '\n'.join(field(src, f) for f in FIELDS)
    # the test sets what is private in the app
    fields = fields.replace('private static Build build;', 'static Build build;').replace('private static final Map<String, Bitmap> icons', 'static final Map<String, Bitmap> icons')
    return HARNESS % {'fields': fields, 'code': '\n'.join(code)}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class LibraryScan(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory(prefix='library_scan_')
        cls.addClassCleanup(t.cleanup)
        d = Path(t.name)
        files = {**STUBS, 'dev/peanuts/ui/Library.java': library(LIBRARY.read_text(encoding='utf-8'))}
        for name, text in files.items():
            (d / 'src' / name).parent.mkdir(parents=True, exist_ok=True)
            (d / 'src' / name).write_text(text, encoding='utf-8')
        (d / 'Runner.java').write_text(RUNNER, encoding='utf-8')
        subprocess.run(['javac', '-encoding', 'UTF-8', '-nowarn', '-d', str(d / 'out'), str(JAVA / 'build/BuildListener.java'), *(str(d / 'src' / n) for n in files)], check=True)
        subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(d / 'run'), str(d / 'Runner.java')], check=True)
        names = re.findall(r'^ +case "(.+)":$', HARNESS, re.M)
        r = subprocess.run(['java', '-cp', str(d / 'run'), 'Runner', str(d / 'out'), *names], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout + r.stderr
        cls.lines = dict(x.split('|', 1) for x in r.stdout.splitlines())

    def check(self, name, **want):
        got = dict(zip(('home', 'scans', 'at_once', 'picks', 'told', 'after', 'cover', 'badges'), self.lines[name].split('|')))
        self.assertEqual({k: got.get(k) for k in want}, {k: str(v) for k, v in want.items()}, name)

    def test_what_worked(self):
        self.check('a rescan', home='Mario Ready, Zelda Build needed', scans=2, at_once=1, after=1)
        self.check('three rescans during a scan', home='Mario Ready, Zelda Build needed', scans=3, at_once=1, after=4)
        self.check('a build ends', home='Zelda Ready', scans=2)
        self.check('the screen is made again during the first scan', home='Zelda Build needed')

    def test_a_build_ends_during_a_scan(self):
        self.check('a build ends during a rescan', home='Zelda Ready', scans=3)

    def test_a_build_ends_during_a_scan_with_its_cover_on_the_screen(self):
        self.check('a build ends during a rescan, its cover on the screen', home='Zelda Ready', scans=3)

    def test_keys_during_the_first_scan(self):
        self.check('the keys are picked during the first scan', home='Zelda Build needed', scans=2)

    def test_the_screen_is_made_again_during_a_scan(self):
        self.check('the screen is made again during a rescan', home='Mario Ready, Zelda Build needed', scans=2, picks=2, told=2, after=1)

    def test_a_queued_scan_outlives_the_screen(self):
        self.check('the screen is made again during a rescan, and another was asked for', home='Mario Ready, Zelda Build needed', scans=3, after=2)

    def test_the_screen_is_made_again_after_a_build(self):
        self.check("the screen is made again between a build's end and its scan", home='Zelda Ready', scans=2)

    def test_one_scan_at_a_time(self):
        self.check("the screen is made again during a rescan, asks for one itself, and is made again later", home='Mario Ready, Zelda Ready', at_once=1)

    def test_what_a_scan_reads_last(self):
        self.check('the screen is made again before the covers and companions are read', home='Mario Ready, Zelda Build needed', cover='true')
        self.check('the companions come after the screen was made again', home='Mario Ready', badges=1)

    def test_a_scan_that_fails(self):
        self.check('a scan fails after the screen was made again', home='Mario Ready, Zelda Build needed', picks=3)   # a pack picked meanwhile waits for either end

    def test_a_failure_after_the_games_ends_no_other_scan(self):
        self.check("a scan's last part fails while the next scan runs", home='Mario Ready, Zelda Ready', at_once=1)


if __name__ == '__main__':
    unittest.main()
