"""A game whose file is gone: Play offers "Pick it again", and the picked file takes the card's place (MainActivity.relink). Leaving that picker without a file ends
it. The screen kept waiting for the file, so the next game added in another way (Folders' Pick, a frontend, Copy into the app) was taken for it: refused as "another
game", or, for another copy of the same title, put in the card's place without a question.

On the JVM: MainActivity's own methods from the button and the ways to add a game to the picker's answer, cut out of the source, with the real reading of the picked
files (Pack, Nup, PathUtil, GameFile). Stand-ins: Android and its picker, which here answers as Android documents it (a picker left without a file: RESULT_CANCELED and
no data, with the request's code), the list of games, the other pickers, and addAll, which only notes the game Add game was given. Skipped without a JDK."""
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
UP = REPO / 'app/src/main/java/dev/peanuts/app'
REAL = ('GameFile', 'GameList', 'Frontend', 'CopyPlan', 'PathUtil', 'Pack', 'PackFind', 'Nup', 'Nsp', 'Zstd', 'Profile', 'ShaderLibs', 'BuildCheck', 'DumpLayout', 'RomfsCheck', 'Streams')
A, B = 0x0100AAAA00010000, 0x0100BBBB00010000
# What is cut out of MainActivity.java, each up to its closing brace
CUT = ('    void relink(Game g) {', '    private void relinkTo(Game g, File game) {', '    private void nupHere(Uri u', '    @Override protected void onActivityResult(',
       '    private void gamePicked(File game) {', '    private void nupPicked(File nup) {', '    private void fromFrontend(File game) {', '    void copied(File game) {',
       '    void addGame() {', '    private void addWithoutAccess() {', '    void pickFolder(int request, String title) {', '    private void pickNup() {', '    void pickNupHere() {',
       '    boolean needAccess(File game) {', '    boolean needAccess() {')

STUBS = {
    'android/content/Context.java': 'package android.content; public class Context { public <T> T getSystemService(Class<T> c) { return null; } }',
    'android/content/Intent.java': '''package android.content;
import android.net.Uri;
public class Intent {
    public static final String ACTION_OPEN_DOCUMENT_TREE = "tree", ACTION_OPEN_DOCUMENT = "document", CATEGORY_OPENABLE = "openable";
    public static final int FLAG_GRANT_READ_URI_PERMISSION = 1, FLAG_GRANT_PERSISTABLE_URI_PERMISSION = 64;
    private Uri data;
    public Intent(String action) {}
    public Intent addCategory(String c) { return this; }
    public Intent setType(String t) { return this; }
    public Intent addFlags(int f) { return this; }
    public Intent putExtra(String k, Uri v) { return this; }
    public Intent setData(Uri u) { data = u; return this; }
    public Uri getData() { return data; }
}''',
    'android/content/DialogInterface.java': 'package android.content; public interface DialogInterface { interface OnClickListener { void onClick(DialogInterface d, int which); } }',
    'android/net/Uri.java': '''package android.net;
public final class Uri {
    private final String s;
    private Uri(String s) { this.s = s; }
    public static Uri parse(String s) { return new Uri(s); }
    public String getAuthority() { return s.split("/")[2]; }
    @Override public String toString() { return s; }
}''',
    'android/provider/DocumentsContract.java': '''package android.provider;
import android.net.Uri;
public final class DocumentsContract {
    public static final String EXTRA_INITIAL_URI = "initial";
    private static String id(Uri u, String kind) {
        int i = u.toString().indexOf(kind);
        if (i < 0) throw new IllegalArgumentException("Invalid URI: " + u);
        return u.toString().substring(i + kind.length());
    }
    public static String getTreeDocumentId(Uri u) { return id(u, "/tree/"); }
    public static String getDocumentId(Uri u) { return id(u, "/document/"); }
}''',
    'android/os/Environment.java': '''package android.os;
import java.io.File;
public final class Environment {
    public static File storage; public static boolean access;
    public static File getExternalStorageDirectory() { return storage; }
    public static boolean isExternalStorageManager() { return access; }
}''',
    'android/os/storage/StorageManager.java': 'package android.os.storage; public class StorageManager { public java.util.List<StorageVolume> getStorageVolumes() { return java.util.List.of(); } }',
    'android/os/storage/StorageVolume.java': 'package android.os.storage; public class StorageVolume { public java.io.File getDirectory() { return null; } public String getUuid() { return null; } }',
    'android/widget/Toast.java': 'package android.widget; public final class Toast { public static final int LENGTH_LONG = 1; }',
    'android/app/Activity.java': '''package android.app;
import android.content.Context;
import android.content.Intent;
public class Activity extends Context {
    public static final int RESULT_OK = -1, RESULT_CANCELED = 0;
    public final java.util.ArrayDeque<Integer> pickers = new java.util.ArrayDeque<>();
    public final java.util.concurrent.ConcurrentLinkedQueue<Runnable> ui = new java.util.concurrent.ConcurrentLinkedQueue<>();
    public void startActivityForResult(Intent i, int request) { pickers.push(request); }
    protected void onActivityResult(int request, int result, Intent data) {}
    public final void runOnUiThread(Runnable r) { ui.add(r); }
    public boolean isFinishing() { return false; }
}''',
    'android/app/AlertDialog.java': '''package android.app;
import android.content.DialogInterface;
public class AlertDialog {
    public static class Builder {
        public Builder setTitle(CharSequence t) { return this; }
        public Builder setMessage(CharSequence m) { return this; }
        public Builder setItems(CharSequence[] items, DialogInterface.OnClickListener l) { return this; }
        public Builder setPositiveButton(CharSequence s, DialogInterface.OnClickListener l) { return this; }
        public Builder setNegativeButton(CharSequence s, DialogInterface.OnClickListener l) { return this; }
        public AlertDialog show() { return null; }
    }
}''',
    'dev/peanuts/ui/Sheet.java': '''package dev.peanuts.ui;
import android.content.DialogInterface;
public class Sheet extends android.app.AlertDialog.Builder {
    public static DialogInterface.OnClickListener items;   // the rows of the last sheet with a list
    public Sheet(android.content.Context c) {}
    @Override public Sheet setTitle(CharSequence t) { return this; }
    @Override public Sheet setItems(CharSequence[] i, DialogInterface.OnClickListener l) { items = l; return this; }
}''',
    'dev/peanuts/ui/Toasts.java': '''package dev.peanuts.ui;
public final class Toasts {
    public static final class Note { public void show() {} }
    public static Note makeText(android.content.Context c, CharSequence t, int ms) { return new Note(); }
}''',
    'dev/peanuts/ui/LibrarySettings.java': '''package dev.peanuts.ui;
public final class LibrarySettings { public static boolean result(android.app.Activity a, int request, int result, android.content.Intent data) { return false; } }''',
    'dev/peanuts/ui/DriverActivity.java': 'package dev.peanuts.ui; public final class DriverActivity { public static final int REQUEST_GAME = -2; public static void open(android.app.Activity a) {} }',
    'dev/peanuts/app/BuildConfig.java': '''package dev.peanuts.app;
public final class BuildConfig {
    public static final String NX_PROFILES = "0100AAAA00010000\\tGame A\\t1\\tabcdef012345\\t0 main=aa\\n0100BBBB00010000\\tGame B\\t1\\tabcdef012345\\t0 main=bb";
    public static final String NX_DMSH_VK_CHAIN = "c0ffee", NX_DMSH_VK_ABI = "abi1", NX_DMSH_VK_ABI_COMPAT = "";
}''',
    # the pickers that are not these ones: no answer here is theirs
    'dev/peanuts/app/Others.java': '''package dev.peanuts.app;
import android.content.Intent;
import android.net.Uri;
import java.io.File;
final class Ondevice { static boolean activityResult(MainActivity a, int request, int result, Intent data) { return false; } }
final class ReadinessActivity { static final int REQUEST = -3, FIX_DRIVER = 1; }
final class GpuDriver { static void picked(MainActivity a, Uri u) { throw new AssertionError(); } }
final class SaveUi { static boolean documentResult(MainActivity a, int request, Uri u) { return false; } }
final class CheatsUi { static boolean documentResult(MainActivity a, int request, Uri u) { return false; } }
final class Lsfg { static String install(MainActivity a, Uri u) { throw new AssertionError(); } }
final class Folders { static boolean activityResult(MainActivity a, int request, File dir) { return false; } }
final class PackUi {
    static boolean documentResult(MainActivity a, int request, Uri u) { return false; }
    static boolean activityResult(MainActivity a, int request, File dir) { return false; }
}
final class AppStorage { static File root; static File root(android.content.Context c) { return root; } }
final class Ui {
    static android.app.AlertDialog.Builder explain(MainActivity a, String title, String text, String detail) { a.did.add("says " + title); return new android.app.AlertDialog.Builder(); }
}
/** Copy into the app: its own request code, and the copy, which is added when it is complete (GameCopy.start) */
final class GameCopy {
    static void pickTree(MainActivity a) { a.startActivityForResult(new Intent("tree"), 50); }
    static boolean activityResult(MainActivity a, int request, Intent data) {
        if (request != 50) return false;
        a.copied(new File(AppStorage.root(a), "games/Game B"));
        return true;
    }
    static void copyNup(MainActivity a, Uri u) { throw new AssertionError(); }
}
/** A file without a path is read through its provider: here it lies in app storage's picked folder, or its provider only streams it */
final class PickedNup {
    static final class Streamed extends java.io.IOException { Streamed() { super("only streams files"); } }
    static Intent pickIntent() { return new Intent("document"); }
    static File picked(MainActivity a, Uri u) throws java.io.IOException {
        if (u.toString().contains("cloud")) throw new Streamed();
        return new File(AppStorage.root(a), "picked/Game A.nup");
    }
    static void forget(MainActivity a, File f) {}
}''',
    'dev/peanuts/app/Game.java': '''package dev.peanuts.app;
import java.util.ArrayList;
import java.util.List;
final class Game implements GameList.View {
    static List<Game> list = new ArrayList<>();
    final String titleId, name, gameDir, packDir; final long used;
    Game(String titleId, String name, String gameDir, String packDir, long used) { this.titleId = titleId; this.name = name; this.gameDir = gameDir; this.packDir = packDir; this.used = used; }
    public String titleId() { return titleId; }
    public String gameDir() { return gameDir; }
    public long used() { return used; }
    static synchronized List<Game> load(android.content.Context c) { return new ArrayList<>(list); }
    static synchronized void save(android.content.Context c, List<Game> l) { list = new ArrayList<>(l); }
}''',
    'dev/peanuts/app/Run.java': '''package dev.peanuts.app;
import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Environment;
import dev.peanuts.ui.Sheet;
import java.io.File;
import java.util.List;
public final class Run {
    static final String DOCS = "content://com.android.externalstorage.documents";
    static MainActivity a;
    static File root;

    /** A new screen with one card, game A, whose file (gone: its name) is not there */
    static Game card(String gone, boolean access) {
        Environment.access = access;
        a = new MainActivity();
        Game g = new Game("0100AAAA00010000", "Game A", new File(Environment.storage, gone).getPath(), "pack A", 7);
        Game.save(a, List.of(g));
        return g;
    }

    /** "Pick it again", as Play's question and the card offer it */
    static void again(Game g) { a.relink(g); }

    /** The picker in front answers: a tree or document of the given ID, or (null) it was left without one */
    static void answer(String id) throws Exception {
        int request = a.pickers.pop();
        a.onActivityResult(request, id == null ? Activity.RESULT_CANCELED : Activity.RESULT_OK, id == null ? null : new Intent("").setData(Uri.parse(DOCS + id)));
        settle();
    }

    /** The screen's own threads end and what they gave the main thread runs */
    static void settle() throws Exception {
        for (boolean again = true; again;) {
            again = false;
            for (Thread t : Thread.getAllStackTraces().keySet()) if (t.getName().startsWith("nx-")) { t.join(); again = true; }
            for (Runnable r; (r = a.ui.poll()) != null; again = true) r.run();
        }
    }

    /** Folders, Pick (or Add game), the given row of its sheet */
    static void add(int row) { a.addGame(); Sheet.items.onClick(null, row); }

    static void result(String name) {
        Game g = Game.list.get(0);
        if (Game.list.size() != 1 || !g.titleId.equals("0100AAAA00010000") || !g.packDir.equals("pack A") || g.used != 7) throw new AssertionError(name + ": the card is not game A's any more");
        System.out.println(name + ": " + (a.did.isEmpty() ? "nothing else" : String.join(", ", a.did)) + "; A = " + root.toPath().relativize(new File(g.gameDir).toPath()));
        if (!a.pickers.isEmpty()) throw new AssertionError(name + ": a picker is still open");
    }

    public static void main(String[] v) throws Exception {
        root = new File(v[0]);
        Environment.storage = new File(root, "sdcard");
        AppStorage.root = new File(root, "app");
        String b = "/tree/primary:Game B", moved = "/tree/primary:Moved/Game A", nup = "/document/primary:Moved/Game A.nup";

        card("Game A", true); add(0); answer(b); result("add");

        // Pick it again, with a file
        again(card("Game A", true)); answer(moved); result("again folder");
        again(card("Game A.nup", true)); answer(nup); result("again nup");
        again(card("Game A.nup", true)); answer("/document/1234"); result("again nup without a path");
        again(card("Game A.nup", false)); answer("/document/1234"); result("again nup without access");
        again(card("Game A", true)); answer(b); result("again other game");
        again(card("Game A", true)); answer(null); again(Game.list.get(0)); answer(moved); result("again second try");

        // Pick it again left without a file, then game B another way
        again(card("Game A", true)); answer(null); add(0); answer(b); result("cancelled folder, Folders");
        again(card("Game A", true)); answer(null); a.frontend(new File(Environment.storage, "Game B")); settle(); result("cancelled folder, frontend");
        again(card("Game A.nup", true)); answer(null); add(1); answer("/document/primary:Game B.nup"); result("cancelled nup, Folders");
        again(card("Game A.nup", false)); answer(null); add(1); answer("/tree/any"); result("cancelled nup without access, Copy into the app");
        again(card("Game A", true)); answer("/tree/cloud"); add(0); answer(b); result("no path, Folders");
        again(card("Game A.nup", true)); answer("/document/cloud"); add(0); answer(b); result("streamed nup, Folders");
        again(card("Game A", false)); add(1); answer("/tree/any"); result("no access, Copy into the app");

        // ... then another copy of game A
        again(card("Game A", true)); answer(null); add(0); answer(moved); result("cancelled folder, a copy of game A");
    }
}''',
}

HOST = '''package dev.peanuts.app;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.os.Environment;
import android.provider.DocumentsContract;
import android.widget.Toast;
import java.io.File;
import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
public final class MainActivity extends Activity {
%s
    final List<String> did = new ArrayList<>();
    private final List<Game> games = new ArrayList<>();
    private File pendingGame, pendingPackPick; private String pendingId; private Game settingsGame;
    void frontend(File game) { fromFrontend(game); }
    private void addAll(List<File> picked, boolean single) { for (File f : picked) did.add("adds " + f.getName()); }
    void error(String m) { did.add("says " + m); }
    void refresh() { games.clear(); games.addAll(Game.load(this)); }
    private void launch(Game g) { did.add("plays " + g.name); }
    private boolean onHome() { return true; }
    private void page(boolean settings) {}
    private void refreshSettings() {}
    private void gameSettingsAgain() {}
    private void openAccessSettings() {}
    private boolean addWithPack(File game, String id, File pack) { throw new AssertionError(); }
}
'''


def cut(src):
    """The request codes, the field and the methods of CUT, as MainActivity.java has them"""
    out = re.findall(r'^    private (?:static final int PICK_GAME = .*|Game relinkFor;)$', src, re.M)
    for head in CUT:
        i = src.index('\n' + head) + 1
        line = src[i:src.index('\n', i)]
        out.append(line if line.endswith('}') else src[i:src.index('\n    }\n', i) + 6])
    return '\n'.join(out)


def dump(d, tid):
    """The least a game's dump needs to be read as one: base/ with an NPDM that has its title ID, and a RomFS"""
    npdm = bytearray(0x100)
    npdm[:4] = b'META'
    struct.pack_into('<II', npdm, 0x70, 0x80, 0x20)
    npdm[0x80:0x84] = b'ACI0'
    struct.pack_into('<Q', npdm, 0x90, tid)
    (d / 'base/exefs').mkdir(parents=True)
    (d / 'base/romfs').mkdir()
    (d / 'base/exefs/main.npdm').write_bytes(npdm)
    (d / 'base/romfs/data.bin').write_bytes(b'data')
    return d


def nup(d, out):
    subprocess.run([sys.executable, str(REPO / 'packer/nup_pack.py'), '--raw', str(d), str(out)], check=True, capture_output=True, text=True)


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class RelinkCancelled(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory(prefix='relink_') as tmp:
            t = Path(tmp)
            sd, app = t / 'sdcard', t / 'app'
            nup(dump(sd / 'Moved/Game A', A), sd / 'Moved/Game A.nup')
            nup(dump(sd / 'Game B', B), sd / 'Game B.nup')
            dump(app / 'games/Game B', B)
            (app / 'picked').mkdir()
            shutil.copy(sd / 'Moved/Game A.nup', app / 'picked')
            files = {**STUBS, 'dev/peanuts/app/MainActivity.java': HOST % cut((UP / 'MainActivity.java').read_text(encoding='utf-8'))}
            for rel, text in files.items():
                (t / 'src' / rel).parent.mkdir(parents=True, exist_ok=True)
                (t / 'src' / rel).write_text(text, encoding='utf-8')
            c = subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(t / 'classes'), *(str(UP / f'{n}.java') for n in REAL), *(str(t / 'src' / r) for r in files)],
                               capture_output=True, text=True)
            if c.returncode:
                raise AssertionError(c.stdout + c.stderr)
            r = subprocess.run(['java', '-cp', str(t / 'classes'), 'dev.peanuts.app.Run', str(t)], capture_output=True, text=True, timeout=120)
            if r.returncode:
                raise AssertionError(r.stdout + r.stderr)
        cls.did = {line[:line.index(':')]: line for line in r.stdout.splitlines()}

    def check(self, *want):
        """Each line of want: the case, what the app then did, and the file game A's card has"""
        self.maxDiff = None
        self.assertEqual('\n'.join(self.did[w[:w.index(':')]] for w in want), '\n'.join(want))

    def test_picking_it_again_still_works(self):
        self.check('again folder: nothing else; A = sdcard/Moved/Game A',
                   'again nup: nothing else; A = sdcard/Moved/Game A.nup',
                   'again nup without a path: nothing else; A = app/picked/Game A.nup',
                   'again nup without access: nothing else; A = app/picked/Game A.nup',
                   'again second try: nothing else; A = sdcard/Moved/Game A',
                   "again other game: says Game B holds another game (0100BBBB00010000), not Game A (0100AAAA00010000). Pick Game A's file, or add it with Add game.; A = sdcard/Game A")

    def test_the_next_game_is_added_after_a_cancelled_pick(self):
        self.check('add: adds Game B; A = sdcard/Game A',
                   'cancelled folder, Folders: adds Game B; A = sdcard/Game A',
                   'cancelled folder, frontend: adds Game B; A = sdcard/Game A',
                   'cancelled nup, Folders: adds Game B.nup; A = sdcard/Game A.nup',
                   'cancelled nup without access, Copy into the app: adds Game B; A = sdcard/Game A.nup')

    def test_the_next_game_is_added_after_a_pick_the_app_cannot_use(self):
        self.check("no path, Folders: says That folder is not on this phone's storage (content://com.android.externalstorage.documents/tree/cloud)., adds Game B; A = sdcard/Game A",
                   'streamed nup, Folders: says Cannot use this file, adds Game B; A = sdcard/Game A.nup',
                   'no access, Copy into the app: adds Game B; A = sdcard/Game A')

    def test_another_copy_of_the_game_does_not_take_the_card_by_itself(self):
        """Add game gets it, which asks whether it replaces the card (askReplace)"""
        self.check('cancelled folder, a copy of game A: adds Game A; A = sdcard/Game A')


if __name__ == '__main__':
    unittest.main()
