"""Peanuts Local: the game page's Play together, its sheet and its pages (dev.peanuts.local.PlayTogether, LocalPage, LocalText; the canvas boards P1 to P10,
T3 and T4). Checks the texts against CONTRACT C8 and the boards word for word (LocalTextJvmTest: every page's sentences and which explanation each room's
state gets), the UI rules on every player-facing string (no separator glyphs, no dashes as punctuation, no emoji, no developer words), the button on both
game page layouts, the controller on every page (A, B, X, Y as the boards show them), the rooms list in the Join page, and that every start goes through
the page's own Play after arming (never a second start path). The JVM part is skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LOCAL = REPO / 'app/src/main/java/dev/peanuts/local'
PAGE = REPO / 'app/src/main/java/dev/peanuts/ui/GamePage.java'
JVM = REPO / 'app/src/jvmtest/java/dev/peanuts/local'

# C8's texts as the boards write them (P1's Host line and P6's reach sentence are the boards' words)
C8 = ['Play together', 'Host a room', 'Others on your Wi-Fi join you', 'Join a room', 'Start game',
      'In the game, open its local play. Everyone else joins from Peanuts on their device.', 'No rooms on this Wi-Fi yet',
      'Both devices need to be on the same Wi-Fi. Some Wi-Fi networks keep devices apart, often guest ones. A phone\'s hotspot works.',
      'The room is full (8 players).', 'Removed by the host.']


def strings(path):
    """The string literals of a Java file, adjacent "a" + "b" joined"""
    src = path.read_text(encoding='utf-8')
    src = re.sub(r'"\s*\+?\s*\n\s*\+?\s*"', '', src)
    return re.findall(r'"((?:[^"\\]|\\.)*)"', src)


def src(name):
    return (LOCAL / name).read_text(encoding='utf-8')


def body(text, head, end):
    return text[text.index(head):text.index(end, text.index(head))]


class Texts(unittest.TestCase):
    def test_c8_word_for_word(self):
        s = strings(LOCAL / 'LocalText.java')
        for t in C8:
            self.assertIn(t, s)

    def test_ui_rules(self):
        start = src('LocalStart.java')
        said = [re.search(r'%s = "([^"]+)"' % k, start).group(1) for k in ('NO_WIFI', 'NOT_ARMED')]
        for f in ('LocalText.java', 'PlayTogether.java', 'LocalPage.java', 'RoomsView.java', 'RoomCode.java', None):
            for t in strings(LOCAL / f) if f else said:
                if ' ' not in t:
                    continue
                self.assertNotRegex(t, '[·•–—…!]| - ', str(f) + ': ' + t)
                self.assertNotRegex(t, '[\U0001F300-\U0001FAFF✨]', str(f) + ': ' + t)
                self.assertNotRegex(t, r'\b(env|JNI|hook|DM_)\b', str(f) + ': ' + t)
                self.assertNotRegex(t, r'\bLoading\b', str(f) + ': ' + t)   # loading is shown, not written


class Wiring(unittest.TestCase):
    def test_tile_after_the_areas(self):
        # one tile in the grid on both layouts (hub), not a button under Play: Play keeps its place while the pack is read
        p = PAGE.read_text(encoding='utf-8')
        self.assertNotIn('PlayTogether.add(', p)
        hub = body(p, 'private static void hub(', '\n    }\n')
        self.assertIn('View local = localTile(a, f, upright);', hub)
        self.assertLess(hub.index('tiles.add(tile(a, GameAreas.area(key)'), hub.index('if (local != null) tiles.add(local);'))
        self.assertLess(hub.index('if (local != null) tiles.add(local);'), hub.index('GameAreas.ADVANCED), got.line(GameAreas.ADVANCED), true'))
        tile = body(p, 'private static View localTile(', '\n    }\n')
        self.assertIn('dev.peanuts.local.PlayTogether.offered(f.titleId, f.packDir, ', tile)
        self.assertIn('dev.peanuts.local.PlayTogether.open(a, f.titleId, f.name, f.gameDir, f.packDir, f.play)', tile)
        self.assertIn('again.run();', tile)   # a pack read only now: the page lays again with the tile
        self.assertIn('if (localTile != null && isIn(now, localTile)) { explainLocal(); return true; }', p)
        self.assertIn('TILE = "Peanuts Local", TILE_LINE = "Play together on this Wi-Fi"', src('LocalText.java'))

    def test_one_check_for_page_and_card(self):
        s = src('PlayTogether.java')
        self.assertIn('public static Boolean offered(String titleId, String packDir, Runnable known) {', s)
        self.assertIn('ldn = LdnGames.offered(titleId, new File(packDir));', s)
        # whoever asks while the main is read is told too: a page that laid again meanwhile gets its tile (seen on the AYN Thor)
        self.assertIn('if (waiting != null) { waiting.add(known); return null; }', s)
        self.assertIn('for (Runnable r : READING.remove(key)) r.run();', s)
        # one reader thread for every main image, not a thread each (#1225): a library of games read at once held one image's tables per thread
        body = s[s.index('public static Boolean offered(String titleId, String packDir, Runnable known) {'):]
        body = body[:body.index('\n    }\n')]
        self.assertIn('READ.execute(() -> {', body)
        self.assertNotIn('new Thread(', body)
        self.assertIn('ExecutorService READ = java.util.concurrent.Executors.newSingleThreadExecutor(', s)
        self.assertNotIn('LdnGames.offered(', (PAGE.parent / 'CardRooms.java').read_text(encoding='utf-8'))

    def test_sheet_entry_stays(self):
        # Home's card (ui-surfaces) builds a Game and opens the sheet: both stay as they are
        s = src('PlayTogether.java')
        self.assertIn('    static void sheet(Activity a, Game g) {', s)
        self.assertIn('Game(String titleId, String name, File gameDir, File packDir, Runnable play)', s)

    def test_start_goes_through_the_pages_play(self):
        s = src('PlayTogether.java')
        start = body(s, 'private static void start(', '\n    }\n')
        self.assertIn('if (!LocalStart.arm(a, g.titleId, join)) {', start)
        self.assertLess(start.index('LocalStart.arm(a, g.titleId, join)'), start.index('done.run();'))
        self.assertLess(start.index('done.run();'), start.index('g.play.run();'))
        self.assertEqual(s.count('g.play.run();'), 1)
        self.assertNotIn('startActivity', s)
        self.assertNotIn('LocalStart.arm(', s.replace(start, ''))   # no other path arms a start

    def test_rooms_nearby_in_the_join_page(self):
        p = src('PlayTogether.java')
        join = body(p, 'private static void join(', '\n    }\n')
        self.assertIn('RoomsView.create(a, g.titleId, picked, details::show)', join)   # T3: the details beside the list
        self.assertIn('RoomsView.create(a, g.titleId, picked)', join)                 # C7's entry point on a phone
        self.assertLess(join.index('p.main.addView(list[0]'), join.index('LocalText.CODE_FIELD'), 'the list above the code field')
        self.assertIn('else room(a, g, list[0], room, room.open(), to, p::close);', join)   # P7: a room picked opens its page (reached when open)
        self.assertNotIn('PL-ROOMS MERGE', p)

    def test_p1_counts_this_titles_rooms(self):
        sheet = body(src('PlayTogether.java'), 'static void sheet(', '\n    }\n')
        self.assertIn('LocalText.nearby(RoomBrowser.nearby(rooms, titleId))', sheet)
        self.assertIn('d[0].setOnDismissListener(x -> browse.stop());', sheet)
        self.assertIn('browse.start();', sheet)
        self.assertIn('PUi.chip(a, LdnGames.tested(titleId) ? "Tested" : "Not tested yet")', sheet)
        n = body(src('RoomBrowser.java'), 'public static int nearby(', '\n    }\n')
        self.assertIn('f.txt.version == RoomTxt.VERSION && f.txt.titleId != null && f.txt.titleId.equalsIgnoreCase(titleId)', n)   # whatever version or mods

    def test_hotspot_guide_from_the_hotspot_sentence(self):
        self.assertIn('LocalPage.note(a, "info", LocalText.HOTSPOT, v -> hotspot(a))', src('PlayTogether.java'))

    def test_beacon_in_the_game_process(self):
        s = src('LocalStart.java')
        start = s[s.index('private static void beaconStart('):s.index('static void wifiLock(')]
        self.assertIn('RoomBrowser.local(app, host.titleId, false)', start)   # main's build and the display version read off the main thread
        self.assertIn('display = host.display != null ? host.display : here.display;', start)
        self.assertIn('RoomBeacon.start(app, host.titleId, build, display, host.mods, host.nickname);', start)
        self.assertNotIn('RoomBeacon.stop', s)   # the beacon and the Wi-Fi lock end with the process, not with the game's screen (GameReturn closes and opens it again)
        self.assertNotIn('registerActivityLifecycleCallbacks', s)
        self.assertNotIn('PL-ROOMS MERGE', s)


class Controller(unittest.TestCase):
    """A, B, X and Y as the boards show them; the face buttons only while a controller is connected, as the bottom screen's"""

    def test_page_keys(self):
        p = src('LocalPage.java')
        key = body(p, 'private boolean key(', '\n    }\n')
        self.assertIn('if (code == KeyEvent.KEYCODE_BUTTON_B) {', key)
        self.assertIn('if (e.getAction() == KeyEvent.ACTION_UP && !e.isCanceled()) d.cancel();', key)   # B: as the system back and the arrow
        self.assertIn('b.performClick()', key)
        self.assertIn('faces.put(KeyEvent.KEYCODE_BUTTON_X, b);', p)
        self.assertIn('faces.put(KeyEvent.KEYCODE_BUTTON_Y, b);', p)
        self.assertIn('pad = Pads.connected(a);', p)
        self.assertIn('if (key == null || !pad) return;', p)   # no face without a controller
        self.assertIn('new BottomPanel.KeyGlyph(', p)
        self.assertIn('PUi.back(a, Feel.button(v -> d.cancel()))', p)
        self.assertIn('d.setOnCancelListener(x -> { if (back != null) back.run(); });', p)
        self.assertIn('Class.forName("dev.peanuts.app.PadFocus").getDeclaredMethod("watch", Window.class)', p)   # the focus frame

    def test_each_page_has_the_boards_buttons(self):
        t = src('PlayTogether.java')
        host = body(t, 'private static void host(', '\n    }\n')
        self.assertIn('p.button(p.keys, "A", LocalText.START, PUi.Kind.PRIMARY', host)          # P2, T4
        self.assertIn('if (p.wide) p.button(p.keys, "X", LocalText.RENAME', host)               # T4
        self.assertIn('p.backButton(p.keys);', host)                                            # B
        self.assertIn('link(a, LocalText.CHANGE, ', host)                                       # P2's Change
        join = body(t, 'private static void join(', '\n    }\n')
        self.assertIn('p.button(code, "A", LocalText.JOIN_BUTTON, PUi.Kind.PRIMARY', join)      # P4
        self.assertIn('p.button(p.keys, "Y", LocalText.CODE_BUTTON, PUi.Kind.TONAL', join)      # P3
        self.assertIn('p.button(p.keys, "A", LocalText.START_AND_JOIN, PUi.Kind.PRIMARY', join) # T3
        self.assertIn('p.button(p.keys, "Y", LocalText.CODE_SHORT, PUi.Kind.TONAL', join)       # T3
        room = body(t, 'private static void room(', '\n    }\n')
        self.assertIn('p.button(p.keys, "A", LocalText.START, PUi.Kind.PRIMARY', room)          # P7
        self.assertIn('p.backButton(p.keys);', room)
        self.assertIn('p.backButton(p.keys);', body(t, 'static void hotspot(', '\n    }\n'))   # P10
        self.assertIn('LocalPage.keys(d[0]);', body(t, 'static void sheet(', '\n    }\n'))     # P1: B closes

    def test_dialogs_take_b(self):
        p = src('LocalPage.java')
        keys = body(p, 'static void keys(AlertDialog d) {', '\n    }\n')
        self.assertIn('if (code != KeyEvent.KEYCODE_BUTTON_B) return false;', keys)
        self.assertIn('x.cancel();', keys)
        for f in ('PlayTogether.java', 'RoomsView.java', 'LocalPage.java'):
            s = src(f)
            for m in re.finditer(r'AlertDialog (\w+) = (?:b|new AlertDialog\.Builder)', s):
                self.assertIn('LocalPage.keys(%s)' % m.group(1) if f != 'LocalPage.java' else 'keys(%s)' % m.group(1), s, f + ': ' + m.group(1))

    def test_unjoinable_rooms_explain(self):
        v = src('RoomsView.java')
        self.assertIn('else if (onFocus == null) LocalPage.explain(a, why(room), null);', v)   # P6 instead of nothing
        self.assertIn('else LocalPage.explain(a, LocalText.unreached(room.name), () -> pick(room, mark, wait));', v)   # P6's Try again

    def test_room_not_open_yet_starts_without_probe(self):
        """The host takes connections only once its game opens the room: a room not open yet is never probed, never shown as reached, and A starts"""
        p = src('PlayTogether.java')
        details = body(p, 'private static final class Details', '\n    }\n')
        show = body(details, 'void show(', '\n        }\n')
        self.assertLess(show.index('if (r.open()) {'), show.index('RoomBrowser.reachable(r.host, r.port)'))   # T3's focus probe only for an open room
        self.assertIn('} else PUi.add(box, PUi.small(a, LocalText.notOpen(LdnGames.play(g.titleId), r.name)), 8);', show)
        pick = body(p, 'void pick() {', '\n        }\n')
        self.assertLess(pick.index('if (!r.open()) {'), pick.index('p.busy(true);'))   # T3's A: no probe, no wait
        self.assertIn('if (to != null) start(a, p, g, to, p::close);', pick)
        room = body(p, 'private static void room(', '\n    }\n')
        self.assertIn('if (reached) PUi.add(card, LocalPage.check(a, LocalText.REACHED, LocalText.JUST_NOW), 12);', room)
        self.assertIn('else PUi.add(card, PUi.small(a, LocalText.notOpen(LdnGames.play(g.titleId), r.name)), 12);', room)
        self.assertIn('room(a, g, list, RoomsView.find(list, to.host(), to.port), true, to, closeJoin)', p)   # a code that answered is reached
        self.assertIn('.setNeutralButton("Start anyway", (x, w) -> start(a, p, g, to, closeJoin))', p)   # a code that does not answer keeps its choice


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_local_text(self):
        srcs = [LOCAL / n for n in ('LocalText.java', 'RoomCompat.java', 'RoomTxt.java', 'RoomState.java', 'LdnGames.java')] + [JVM / 'LocalTextJvmTest.java']
        with tempfile.TemporaryDirectory() as t:
            r = subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', t, *map(str, srcs)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run(['java', '-cp', t, 'dev.peanuts.local.LocalTextJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


# What the cut code calls, each as Android's own does where it matters: a dialog that is cancelled or dismissed no longer shows from that moment on
STAND_INS = {
    'android/util/Log.java': 'package android.util; public class Log { public static int w(String t, String s) { return 0; } }',
    'android/util/SparseArray.java': 'package android.util; public class SparseArray<E> extends java.util.HashMap<Integer, E> { private static final long serialVersionUID = 1; }',
    'android/app/Activity.java': 'package android.app; public class Activity { public boolean finishing; public boolean isFinishing() { return finishing; } }',
    'android/app/AlertDialog.java': 'package android.app; public class AlertDialog extends Dialog { }',
    'android/app/Dialog.java': '''package android.app;
public class Dialog {
    public interface OnKey { boolean onKey(Dialog d, int code, android.view.KeyEvent e); }
    private boolean showing;
    private OnKey key;
    private java.util.function.Consumer<Dialog> cancelled;
    public void setOnKeyListener(OnKey k) { key = k; }
    public void setOnCancelListener(java.util.function.Consumer<Dialog> c) { cancelled = c; }
    public void show() { showing = true; }
    public boolean isShowing() { return showing; }
    public void dismiss() { showing = false; }
    public void cancel() { dismiss(); if (cancelled != null) cancelled.accept(this); }
    public void press(int code) { for (int action = 0; action < 2; action++) key.onKey(this, code, new android.view.KeyEvent(action)); }
}''',
    'android/view/KeyEvent.java': '''package android.view;
public class KeyEvent {
    public static final int ACTION_DOWN = 0, ACTION_UP = 1, KEYCODE_BUTTON_B = 97;
    private final int action;
    public KeyEvent(int action) { this.action = action; }
    public int getAction() { return action; }
    public int getRepeatCount() { return 0; }
    public boolean isCanceled() { return false; }
}''',
    'android/view/View.java': '''package android.view;
public class View {
    public static final int VISIBLE = 0, GONE = 8;
    private boolean enabled = true;
    public Runnable click;
    public void setVisibility(int v) { }
    public boolean isShown() { return true; }
    public void setEnabled(boolean on) { enabled = on; }
    public boolean isEnabled() { return enabled; }
    public boolean performClick() { if (enabled) click.run(); return true; }
}''',
    'dev/peanuts/ui/Sheet.java': '''package dev.peanuts.ui;
public class Sheet {
    public Sheet(android.app.Activity a) { }
    public Sheet setTitle(String s) { return this; }
    public Sheet setMessage(String s) { return this; }
    public Sheet setNegativeButton(String s, Runnable r) { return this; }
    public android.app.AlertDialog create() { return new android.app.AlertDialog(); }
}''',
    'dev/peanuts/local/LocalPage.java': '''package dev.peanuts.local;
import android.app.*;
import android.util.SparseArray;
import android.view.*;
final class LocalPage {
    final Dialog d = new Dialog();
    final View start = new View();   // the page's Start game
    private final SparseArray<View> faces = new SparseArray<>();
    private final java.util.List<View> buttons = java.util.List.of(start);
    private final View wait = new View();
    private Runnable back;
    LocalPage() {
        @LISTENERS@
    }
    static void keys(AlertDialog d) { }
@LOCAL_PAGE@
}''',
    'dev/peanuts/local/LocalStart.java': '''package dev.peanuts.local;
import java.util.concurrent.*;
final class LocalStart {
    static final String TAG = "local", NOT_ARMED = "The game was not started. Try again.";
    static void modsForecast(android.app.Activity a, String titleId, String gameDir, String packDir) {   // the mods' hashes: until the test ends them
        CountDownLatch end = new CountDownLatch(1);
        StartGame.HASHING.add(end);
        try { end.await(120, TimeUnit.SECONDS); } catch (InterruptedException e) { throw new IllegalStateException(e); }
    }
    static boolean arm(android.app.Activity a, String titleId, RoomCode.Endpoint join) { StartGame.did.add(join == null ? "armed as host" : "armed to join"); return true; }
}''',
    'dev/peanuts/local/StartGame.java': '''package dev.peanuts.local;
import android.app.*;
import java.io.File;
import java.util.*;
import java.util.concurrent.*;
public final class StartGame {
    static final BlockingQueue<CountDownLatch> HASHING = new LinkedBlockingQueue<>();
    static final BlockingQueue<Runnable> POSTED = new LinkedBlockingQueue<>();   // for the main thread, which is main() here
    static List<String> did = new ArrayList<>();
    static final class Handler { void post(Runnable r) { POSTED.add(r); } }
    static final Handler UI = new Handler();
    static final class Game {
        final String titleId = "0100000000010000";
        final File gameDir = new File("game"), packDir = new File("pack");
        final Runnable play = () -> did.add("played");
    }
@START@

    static final Game GAME = new Game();
    static final RoomCode.Endpoint ROOM = new RoomCode.Endpoint(0x0A000002, 11452);

    static LocalPage page(Activity a, RoomCode.Endpoint join) {
        LocalPage p = new LocalPage().onBack(() -> did.add("went back"));
        p.start.click = () -> start(a, p, GAME, join, p::close);
        p.d.show();
        return p;
    }

    /** What the tap began: the hashes, running until ended */
    static CountDownLatch hashing() throws InterruptedException { return Objects.requireNonNull(HASHING.poll(60, TimeUnit.SECONDS), "no hash run began"); }

    static void end(CountDownLatch hash) throws InterruptedException {
        hash.countDown();
        Objects.requireNonNull(POSTED.poll(60, TimeUnit.SECONDS), "nothing came back to the main thread").run();
    }

    static void say(String what) { System.out.println(what + ": " + String.join(", ", did)); did = new ArrayList<>(); }

    public static void main(String[] args) throws Exception {
        Activity a = new Activity();
        LocalPage p = page(a, null);
        p.start.performClick();
        p.start.performClick();   // off while the page works
        end(hashing());
        say("waited on the page");

        p = page(a, null);
        p.start.performClick();
        p.d.press(android.view.KeyEvent.KEYCODE_BUTTON_B);
        end(hashing());
        say("B");

        p = page(a, null);
        p.start.performClick();
        p.d.cancel();
        end(hashing());
        say("the system back");

        for (boolean firstEndsFirst : new boolean[]{true, false}) {
            p = page(a, null);
            p.start.performClick();
            CountDownLatch first = hashing();
            p.d.cancel();
            p = page(a, ROOM);
            p.start.performClick();
            CountDownLatch second = hashing();
            end(firstEndsFirst ? first : second);
            end(firstEndsFirst ? second : first);
            say("back, then a room, the " + (firstEndsFirst ? "first" : "second") + " start ready first");
        }

        p = page(a, ROOM);   // A on a room of a wide page's list: a row is not one of the buttons busy() turns off
        p.start.click.run();
        p.start.click.run();
        CountDownLatch one = hashing(), two = hashing();
        end(one);
        end(two);
        say("A twice on a room");

        p = page(a, null);
        p.start.performClick();
        a.finishing = true;
        end(hashing());
        say("the launcher closed");
    }
}''',
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class StartGame(unittest.TestCase):
    """Start game hashes the mods first, on a thread; the page can be closed meanwhile (LocalPage.busy leaves B and back on). PlayTogether.start and the
    page's keys, busy and close are the app's own, cut out of the sources; the test ends each hash run itself."""

    @classmethod
    def setUpClass(cls):
        page = src('LocalPage.java')
        listeners = [body(page, head, '\n').strip() for head in ('        d.setOnKeyListener(', '        d.setOnCancelListener(')]
        methods = [body(page, head, '\n') for head in ('    public LocalPage onBack(', '    public void close()')]
        methods += [body(page, head, '\n    }\n') + '\n    }' for head in ('    private boolean key(', '    public void busy(')]
        start = body(src('PlayTogether.java'), '    private static void start(', '\n    }\n') + '\n    }'
        with tempfile.TemporaryDirectory() as t:
            files = [LOCAL / 'RoomCode.java']
            for name, text in STAND_INS.items():
                files.append(Path(t, 'src', name))
                files[-1].parent.mkdir(parents=True, exist_ok=True)
                files[-1].write_text(text.replace('@LISTENERS@', '\n        '.join(listeners)).replace('@LOCAL_PAGE@', '\n'.join(methods)).replace('@START@', start), encoding='utf-8')
            r = subprocess.run(['javac', '-encoding', 'UTF-8', '-d', t, *map(str, files)], capture_output=True, text=True)
            if r.returncode:
                raise AssertionError(r.stdout + r.stderr)
            r = subprocess.run(['java', '-cp', t, 'dev.peanuts.local.StartGame'], capture_output=True, text=True, timeout=300)
            if r.returncode:
                raise AssertionError(r.stdout + r.stderr)
        cls.did = dict(line.split(': ', 1) for line in r.stdout.splitlines())

    def test_a_page_that_stays_starts_the_game_once(self):
        self.assertEqual(self.did['waited on the page'], 'armed as host, played')

    def test_a_page_the_player_left_starts_nothing(self):
        for way in ('B', 'the system back'):
            with self.subTest(way):
                self.assertEqual(self.did[way], 'went back')
        self.assertEqual(self.did['the launcher closed'], '')

    def test_only_the_open_page_starts(self):
        for first in ('first', 'second'):
            with self.subTest(ready_first=first):
                self.assertEqual(self.did['back, then a room, the %s start ready first' % first], 'went back, armed to join, played')

    def test_one_start_of_a_page(self):
        self.assertEqual(self.did['A twice on a room'], 'armed to join, played')


if __name__ == '__main__':
    unittest.main()
