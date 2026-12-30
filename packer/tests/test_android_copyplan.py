"""The launcher's Copy into the app. CopyPlanJvm: where a copy goes, which provider names are refused, and the free-space check (CopyPlan.java with
app/src/jvmtest's CopyPlanJvmTest). CopyEnd: who is told that a copy ended when Android made the launcher's screen again meanwhile. Skipped without a JDK."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
APP = REPO / 'app/src/main/java/dev/peanuts/app'
SRC = APP / 'CopyPlan.java'
TEST = REPO / 'app/src/jvmtest/java/dev/peanuts/app/CopyPlanJvmTest.java'


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class CopyPlanJvm(unittest.TestCase):
    def test_jvm(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(['javac', '-Xlint:all', '-Werror', '-encoding', 'UTF-8', '-d', d, str(SRC), str(TEST)], check=True, capture_output=True, text=True)
            r = subprocess.run(['java', '-cp', d, 'dev.peanuts.app.CopyPlanJvmTest'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


# Android and the parts of the app around GameCopy: only what it, and MainActivity's three methods below, call. File name -> source
STANDINS = {
    'android/content/Context.java': """package android.content;
public class Context {
    public static java.io.File files;
    public java.io.File getExternalFilesDir(String type) { return files; }
    public ContentResolver getContentResolver() { return new ContentResolver(); }
}""",
    'android/content/Intent.java': """package android.content;
public class Intent {
    public static final String ACTION_OPEN_DOCUMENT_TREE = "tree"; public static final int FLAG_GRANT_READ_URI_PERMISSION = 1, FLAG_GRANT_PERSISTABLE_URI_PERMISSION = 64;
    private final String data;
    public Intent(String action) { data = action; }
    public Intent addFlags(int f) { return this; }
    public android.net.Uri getData() { return new android.net.Uri(data); }
}""",
    'android/content/SharedPreferences.java': """package android.content;
public class SharedPreferences {
    public SharedPreferences edit() { return this; }
    public SharedPreferences putString(String k, String v) { return this; }
    public boolean commit() { return true; }
}""",
    'android/net/Uri.java': """package android.net;
public class Uri { private final String s; public Uri(String s) { this.s = s; } @Override public String toString() { return s; } }""",
    'android/provider/OpenableColumns.java': 'package android.provider; public interface OpenableColumns { String DISPLAY_NAME = "name", SIZE = "size"; }',
    'android/provider/DocumentsContract.java': """package android.provider;
import android.net.Uri;
public class DocumentsContract {
    public static class Document { public static final String COLUMN_DOCUMENT_ID = "id", COLUMN_DISPLAY_NAME = "name", COLUMN_MIME_TYPE = "mime", COLUMN_SIZE = "size", MIME_TYPE_DIR = "dir"; }
    public static String getTreeDocumentId(Uri u) { return u.toString(); }
    public static Uri buildDocumentUriUsingTree(Uri tree, String id) { return new Uri(id); }
    public static Uri buildChildDocumentsUriUsingTree(Uri tree, String id) { return new Uri("children:" + id); }
}""",
    'android/database/Cursor.java': """package android.database;
import java.io.File; import java.util.*;
public class Cursor implements AutoCloseable {
    private final List<File> rows; private final String[] cols; private int at = -1;
    public Cursor(List<File> rows, String[] cols) { this.rows = rows; this.cols = cols; }
    public boolean moveToNext() { return ++at < rows.size(); }
    public boolean moveToFirst() { at = 0; return !rows.isEmpty(); }
    public String getString(int c) { File f = rows.get(at); return cols[c].equals("id") ? f.getPath() : cols[c].equals("name") ? f.getName() : f.isDirectory() ? "dir" : "file"; }
    public long getLong(int c) { return rows.get(at).length(); }
    public boolean isNull(int c) { return false; }
    @Override public void close() {}
}""",
    # The provider: a folder of this computer. The copy stops in front of the last file until the test lets it go on; broken: that file cannot be read
    'android/content/ContentResolver.java': """package android.content;
import android.database.Cursor; import android.net.Uri; import java.io.*; import java.util.*; import java.util.concurrent.*;
public class ContentResolver {
    public static final CountDownLatch inside = new CountDownLatch(1), goOn = new CountDownLatch(1);
    public static volatile boolean broken;
    public void takePersistableUriPermission(Uri u, int flags) {}
    public Cursor query(Uri u, String[] cols, String a, String[] b, String c) {
        String s = u.toString();
        if (!s.startsWith("children:")) return new Cursor(List.of(new File(s)), cols);
        File[] k = new File(s.substring(9)).listFiles();
        Arrays.sort(k);
        return new Cursor(Arrays.asList(k), cols);
    }
    public InputStream openInputStream(Uri u) throws IOException {
        if (u.toString().endsWith("last")) {
            inside.countDown();
            try { goOn.await(); } catch (InterruptedException e) { throw new IOException(e); }
            if (broken) throw new IOException("the card was taken out");
        }
        return new FileInputStream(u.toString());
    }
}""",
    'android/view/WindowManager.java': """package android.view;
public class WindowManager {
    public static class LayoutParams { public static final int FLAG_KEEP_SCREEN_ON = 128; }
    public static class BadTokenException extends RuntimeException { public BadTokenException(String s) { super(s); } }
}""",
    'android/view/Window.java': 'package android.view; public class Window { public void addFlags(int f) {} public void clearFlags(int f) {} }',
    'android/widget/TextView.java': 'package android.widget; public class TextView { public void setTextSize(float s) {} public void setText(CharSequence s) {} }',
    'android/widget/Toast.java': 'package android.widget; public class Toast { public static final int LENGTH_LONG = 1; }',
    'android/content/DialogInterface.java': 'package android.content; public interface DialogInterface { interface OnClickListener { void onClick(DialogInterface d, int which); } }',
    # As Android: the windows of a destroyed activity are taken away with it. One that is closed after that, or opened on it, throws
    'android/app/AlertDialog.java': """package android.app;
public class AlertDialog implements android.content.DialogInterface {
    private final Activity owner; private boolean showing = true;
    public AlertDialog(Activity a) { owner = a; if (a.isDestroyed()) throw new android.view.WindowManager.BadTokenException("is your activity running?"); }
    public void dismiss() { if (showing && owner.isDestroyed()) throw new IllegalArgumentException("View not attached to window manager"); showing = false; }
}""",
    'android/app/Activity.java': """package android.app;
import java.util.concurrent.*;
public class Activity extends android.content.Context {
    private static Thread main;
    public static final ExecutorService MAIN = Executors.newSingleThreadExecutor(r -> { main = new Thread(r, "main"); main.setDaemon(true); return main; });
    public boolean finishing, destroyed;
    private final android.view.Window window = new android.view.Window();
    public boolean isFinishing() { return finishing; }
    public boolean isDestroyed() { return destroyed; }
    public android.view.Window getWindow() { return window; }
    public void startActivityForResult(android.content.Intent i, int request) {}
    protected void onResume() {}
    public final void runOnUiThread(Runnable r) { if (Thread.currentThread() == main) r.run(); else MAIN.execute(() -> { try { r.run(); } catch (Throwable t) { t.printStackTrace(); System.exit(3); } }); }
}""",
    'dev/peanuts/ui/Sheet.java': """package dev.peanuts.ui;
import android.app.*; import android.content.DialogInterface.OnClickListener;
public class Sheet {
    private final Activity a; private String says;
    public Sheet(Activity a) { this.a = a; }
    public Sheet setMessage(CharSequence s) { says = s.toString(); return this; }
    public Sheet setPositiveButton(CharSequence s, OnClickListener l) { return this; }
    public Sheet setNegativeButton(CharSequence s, OnClickListener l) { return this; }
    public Sheet setCancelable(boolean on) { return this; }
    public AlertDialog show() { AlertDialog d = new AlertDialog(a); if (says != null) System.out.println(a + " says: " + says); return d; }
}""",
    'dev/peanuts/ui/Toasts.java': """package dev.peanuts.ui;
public class Toasts { private final String s; private Toasts(String s) { this.s = s; }
    public static Toasts makeText(android.content.Context c, CharSequence s, int length) { return new Toasts(c + " note: " + s); } public void show() { System.out.println(s); } }""",
    'dev/peanuts/app/Around.java': """package dev.peanuts.app;
import android.app.Activity; import android.content.Context;
class AppStorage { static java.io.File root(Context c) { return c.getExternalFilesDir(null); } }
class Prefs { static android.content.SharedPreferences of(Context c) { return new android.content.SharedPreferences(); } }
class Nup { static String extOf(String name) { throw new AssertionError("only for a picked file"); } }
class Game { static java.util.List<Game> load(Context c) { return new java.util.ArrayList<>(); } }
class Ui {
    static android.widget.TextView small(Activity a, CharSequence s) { return new android.widget.TextView(); }
    static dev.peanuts.ui.Sheet sheet(Activity a, CharSequence title, android.widget.TextView t) { return new dev.peanuts.ui.Sheet(a); }
}""",
    # The launcher's screen: @METHODS@ are the real MainActivity's onResume, copied and error. gamePicked is where Add game's own way begins, as for a picked game
    'dev/peanuts/app/MainActivity.java': """package dev.peanuts.app;
import android.widget.Toast; import java.io.File; import java.util.*;
public class MainActivity extends android.app.Activity {
    private static int made; private final int number = ++made;
    private boolean resumed; private final Object gameBox = null; private final List<Game> games = new ArrayList<>();
    private void refresh() {}
    private void onResumeViews() {}
    private void updateTick() {}
    @Override public String toString() { return "screen " + number + (destroyed ? " (destroyed)" : ""); }
    private void gamePicked(File game) { System.out.println(this + " adds: " + game.getName()); }
@METHODS@
}""",
    # What the player and Android do. a[0]: what happens while the last file is copied; a[1]: the folder that is picked
    'dev/peanuts/app/CopyEnd.java': """package dev.peanuts.app;
import android.app.Activity; import android.content.*; import java.io.File;
public class CopyEnd {
    static MainActivity at;
    static void main(Runnable r) throws Exception { Activity.MAIN.submit(r).get(); }
    static void open() { at = new MainActivity(); at.onResume(); }
    static void again() { at.destroyed = true; open(); }   // Android makes the screen again: the old one is destroyed, then the new one comes up
    static void pick(String folder) { GameCopy.activityResult(at, GameCopy.PICK_TREE, new Intent(folder)); }
    static void end() throws Exception {
        for (Thread t : Thread.getAllStackTraces().keySet()) if (t.getName().equals("game-copy")) t.join();
        main(() -> {});
    }
    public static void main(String[] a) throws Exception {
        Context.files = new File(a[2]);
        ContentResolver.broken = a[0].contains("broken");
        main(CopyEnd::open);
        main(() -> pick(a[1]));
        ContentResolver.inside.await();
        if (a[0].contains("again")) main(CopyEnd::again);
        if (a[0].contains("closed")) at.finishing = true;   // the player leaves the launcher: Android destroys its screen a little later
        ContentResolver.goOn.countDown();
        end();
        String[] in = CopyPlan.games(Context.files).list();
        System.out.println("copies in the app: " + (in == null ? "" : String.join(", ", in)));
        if (a[0].contains("closed")) main(CopyEnd::again);
        main(() -> at.onResume());   // back from another screen: nothing is told a second time
        if (a[0].contains("twice")) { main(() -> pick(a[1])); end(); }
    }
}""",
}


def method(src, signature):
    """A method of a Java source at the class's indentation, whole"""
    at = src.index(signature)
    line = src[at:src.index('\n', at)]
    return line if line.endswith('}') else src[at:src.index('\n    }\n', at) + 6]


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class CopyEnd(unittest.TestCase):
    """The whole of GameCopy.java and CopyPlan.java, and MainActivity's own onResume, copied and error, with stand-ins for the rest"""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='copyend_')
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        if shutil.disk_usage(cls.root).free < 3 << 30:
            raise unittest.SkipTest('less than 3 GiB free: the copy itself asks for 2')
        main = (APP / 'MainActivity.java').read_text(encoding='utf-8')
        cut = [method(main, s) for s in ('@Override protected void onResume()', 'void copied(File game)', 'void error(String msg)')]
        files = dict(STANDINS)
        files['dev/peanuts/app/MainActivity.java'] = files['dev/peanuts/app/MainActivity.java'].replace('@METHODS@', '\n'.join(cut))
        # the other parts that onResume tells of the resume: they do nothing here
        for name, call in re.findall(r'^ +((?:\w+\.)*[A-Z]\w*)\.(\w+)\(this\);', cut[0], re.M):
            if name != 'GameCopy':
                pkg, _, cl = ('dev.peanuts.app.' + name if '.' not in name else name).rpartition('.')
                files['/'.join([*pkg.split('.'), cl + '.java'])] = f'package {pkg}; public class {cl} {{ public static void {call}(android.app.Activity a) {{}} }}'
        for name, text in files.items():
            f = cls.root / 'src' / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding='utf-8')
        dump = cls.root / 'Kart Game'
        for name in ('base/exefs/main.npdm', 'base/exefs/main', 'base/romfs/last'):
            (dump / name).parent.mkdir(parents=True, exist_ok=True)
            (dump / name).write_bytes(name.encode() * 100)
        cls.dump, cls.classes = dump, cls.root / 'classes'
        sources = [APP / 'GameCopy.java', SRC, *sorted((cls.root / 'src').rglob('*.java'))]
        r = subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(cls.classes), *map(str, sources)], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stderr)

    def told(self, what):
        with tempfile.TemporaryDirectory(dir=self.root) as files:
            r = subprocess.run(['java', '-cp', str(self.classes), 'dev.peanuts.app.CopyEnd', what, str(self.dump), files], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            return r.stdout.replace(files, '<app>').splitlines()

    def test_the_screen_stays(self):
        self.assertEqual(self.told('stays'), ['screen 1 note: Copied into the app: Kart Game', 'screen 1 adds: Kart Game', 'copies in the app: Kart Game'])
        self.assertEqual(self.told('stays, broken'), ['screen 1 says: Not copied: the card was taken out. Nothing of the copy is kept.', 'copies in the app: '])

    def test_the_screen_is_made_again(self):
        self.assertEqual(self.told('again, twice'), [
            'screen 2 note: Copied into the app: Kart Game', 'screen 2 adds: Kart Game', 'copies in the app: Kart Game',
            'screen 2 says: Not copied: a copy named Kart Game is already in the app (<app>/games/Kart Game): remove that game with its copy first, or pick it there. Nothing of the copy is kept.'])

    def test_the_screen_is_made_again_and_the_copy_fails(self):
        self.assertEqual(self.told('again, broken'), ['screen 2 says: Not copied: the card was taken out. Nothing of the copy is kept.', 'copies in the app: '])

    def test_no_screen_until_the_app_is_opened_again(self):
        self.assertEqual(self.told('again, closed'), ['copies in the app: Kart Game', 'screen 3 note: Copied into the app: Kart Game', 'screen 3 adds: Kart Game'])


if __name__ == '__main__':
    unittest.main()
