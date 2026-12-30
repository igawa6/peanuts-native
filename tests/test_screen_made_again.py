"""Long work of the launcher ends while Android has made its screen again (dark mode by schedule, a fold, a controller; the manifest keeps the screen for a turn only).
The wait dialog went with the old screen, so closing it, or showing the result on that screen, ended the launcher's process and a build running in it.

On the JVM, each end twice: the screen kept, and the screen made again before the work ended. Compiled as they are: PackUi, SaveUi and StorageUi, with SaveStore, SaveZip,
CopyPlan, EmulatorSave, StorageScan, PrepareText and SiteRules. Cut out of their files at test time: Ui's end of work, UserSaves.confirmCopy, Folders.setPack,
MainActivity.error, Library's Build all check, and SiteLink's link and code. The rest is a stand-in: the main thread, the lists and settings, the pack's own zip
and check, the site.

What the stand-in dialog takes from Android: when an activity is destroyed the window manager removes its dialogs' windows and does not tell the dialogs
(WindowManagerGlobal.closeAll). A dialog left like that still says isShowing(), its dismiss() throws IllegalArgumentException, and show() on a destroyed activity throws
BadTokenException. The app's own code counts on the same: ui/Toasts.java dismiss, app/DefaultSaves.java and ui/PackImportUi.java ("its activity is gone").
Skipped without a JDK."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / 'app/src/main/java/dev/peanuts'
AS_IS = ('PackUi', 'SaveUi', 'StorageUi', 'SaveStore', 'SaveZip', 'CopyPlan', 'EmulatorSave', 'StorageScan', 'PrepareText', 'SiteRules')


def cut(rel, *signatures, optional=False):
    """The methods (or one-line members) that start with these texts, out of the app's file as they are"""
    src = (SRC / rel).read_text(encoding='utf-8')
    out = []
    for s in signatures:
        at = src.find('\n    ' + s)
        if at < 0 and optional:   # a helper the version under test does not have (its callers do not name it then)
            continue
        assert at >= 0, f'{rel} has no {s}'
        line = src[at + 1:src.index('\n', at + 1)]
        out.append(line if line.split('//')[0].rstrip().endswith(('}', ';')) else src[at + 1:src.index('\n    }\n', at) + 7])
    return '\n'.join(out)


ANDROID = {
    'android/app/Phone.java': '''package android.app;
import java.util.*;
import java.util.function.BooleanSupplier;
/** The app's process: its main thread (the test's own), what it did, and what ended it */
public final class Phone {
    private static final class Task { long at; Runnable r; }
    private static final List<Task> tasks = new ArrayList<>();
    public static final Thread MAIN = Thread.currentThread();
    public static final List<String> toasts = new ArrayList<>();
    public static java.io.File dir;
    public static Throwable crash;
    public static void post(Runnable r, long ms) { Task t = new Task(); t.at = System.nanoTime() + ms * 1000000; t.r = r; synchronized (tasks) { tasks.add(t); } }
    public static void restart() { synchronized (tasks) { tasks.clear(); } crash = null; toasts.clear(); }
    public static void remove(Runnable r) { synchronized (tasks) { tasks.removeIf(t -> t.r == r); } }
    private static Runnable next() {
        synchronized (tasks) {
            for (Task t : tasks) if (t.at <= System.nanoTime()) { tasks.remove(t); return t.r; }
            return null;
        }
    }
    /** The main thread runs what is posted until this holds. What it throws ends the process: nothing more runs */
    public static void run(BooleanSupplier until) throws InterruptedException {
        for (long end = System.nanoTime() + 60000000000L; crash == null; ) {
            boolean over = until.getAsBoolean();   // asked first: what a thread posted before its end is still run
            Runnable r = next();
            if (r != null) { try { r.run(); } catch (RuntimeException e) { crash = e; } continue; }
            if (over) return;
            if (System.nanoTime() > end) throw new IllegalStateException("the work did not end in 60 s");
            Thread.sleep(5);
        }
    }
    public static boolean idle() {   // none of the app's own threads is left
        for (Thread t : Thread.getAllStackTraces().keySet()) if (t.isAlive() && t.getName().matches("(nx|site|peanuts).*")) return false;
        return true;
    }
}''',
    'android/app/Activity.java': '''package android.app;
import android.content.*;
import java.util.*;
public class Activity extends Context {
    public final List<AlertDialog> windows = new ArrayList<>();
    private boolean destroyed;
    public boolean isFinishing() { return false; }
    public boolean isDestroyed() { return destroyed; }
    public void runOnUiThread(Runnable r) { if (Thread.currentThread() == Phone.MAIN) r.run(); else Phone.post(r, 0); }
    public void startActivityForResult(Intent i, int request) {}
    public void startActivity(Intent i) {}
    public void destroy() { destroyed = true; windows.clear(); }   // the window manager takes the windows; no dialog hears of it
}''',
    'android/app/AlertDialog.java': '''package android.app;
import android.content.*;
import android.view.*;
import android.widget.Button;
import java.util.*;
public class AlertDialog implements DialogInterface {
    public static final int BUTTON_POSITIVE = -1, BUTTON_NEGATIVE = -2;
    private final Activity page;
    public String title = "";
    private String message = "";
    private View view;
    private boolean showing;
    private DialogInterface.OnClickListener yes, no, items;
    AlertDialog(Activity page) { this.page = page; }
    public String text() { return message + (view == null ? "" : view.words()); }
    public boolean isShowing() { return showing; }
    public void show() {
        if (page.isDestroyed()) throw new WindowManager.BadTokenException("Unable to add window; is your activity running?");
        page.windows.add(this);
        showing = true;
    }
    public void dismiss() {
        if (!showing) return;
        showing = false;
        if (!page.windows.remove(this)) throw new IllegalArgumentException("View not attached to window manager");
    }
    public void setOnCancelListener(DialogInterface.OnCancelListener l) {}
    public Button getButton(int which) { return new Button(page); }
    public void press(int which) { DialogInterface.OnClickListener l = which == BUTTON_POSITIVE ? yes : which == BUTTON_NEGATIVE ? no : items; if (l != null) l.onClick(this, which); if (showing) dismiss(); }
    public static class Builder {
        private final AlertDialog d;
        public Builder(Context c) { d = new AlertDialog((Activity) c); }
        public Builder setTitle(CharSequence s) { d.title = s == null ? "" : s.toString(); return this; }
        public Builder setMessage(CharSequence s) { d.message = s.toString(); return this; }
        public Builder setView(View v) { d.view = v; return this; }
        public Builder setCancelable(boolean on) { return this; }
        public Builder setPositiveButton(CharSequence s, DialogInterface.OnClickListener l) { d.yes = l; return this; }
        public Builder setNegativeButton(CharSequence s, DialogInterface.OnClickListener l) { d.no = l; return this; }
        public Builder setItems(CharSequence[] s, DialogInterface.OnClickListener l) { d.items = l; return this; }
        public Builder setOnDismissListener(DialogInterface.OnDismissListener l) { return this; }
        public AlertDialog create() { return d; }
        public AlertDialog show() { AlertDialog x = create(); x.show(); return x; }
    }
}''',
    'android/app/ActivityManager.java': '''package android.app;
public class ActivityManager {
    public static class RunningAppProcessInfo { public String processName; }
    public java.util.List<RunningAppProcessInfo> getRunningAppProcesses() { return null; }
}''',
    'android/content/DialogInterface.java': '''package android.content;
public interface DialogInterface {
    interface OnClickListener { void onClick(DialogInterface d, int which); }
    interface OnCancelListener { void onCancel(DialogInterface d); }
    interface OnDismissListener { void onDismiss(DialogInterface d); }
}''',
    'android/content/Context.java': '''package android.content;
import java.io.File;
public class Context {
    public static final String ACTIVITY_SERVICE = "activity";
    public Context getApplicationContext() { return new Context(); }
    public ContentResolver getContentResolver() { return new ContentResolver(); }
    public Object getSystemService(String name) { return null; }
    public File getFilesDir() { return new File(android.app.Phone.dir, "files"); }
    public File getCacheDir() { return new File(android.app.Phone.dir, "cache"); }
    public File getNoBackupFilesDir() { return new File(android.app.Phone.dir, "no_backup"); }
}''',
    'android/content/ContentResolver.java': '''package android.content;
import android.net.Uri;
import java.io.*;
public class ContentResolver {
    public InputStream openInputStream(Uri u) throws IOException { return new FileInputStream(u.toString()); }
    public OutputStream openOutputStream(Uri u, String mode) throws IOException { return new FileOutputStream(u.toString()); }
    public android.database.Cursor query(Uri u, String[] c, String s, String[] a, String o) { return null; }
}''',
    'android/content/ActivityNotFoundException.java': 'package android.content; public class ActivityNotFoundException extends RuntimeException { private static final long serialVersionUID = 1; }',
    'android/content/Intent.java': '''package android.content;
public class Intent {
    public static final String ACTION_OPEN_DOCUMENT = "", ACTION_CREATE_DOCUMENT = "", ACTION_OPEN_DOCUMENT_TREE = "", ACTION_VIEW = "", CATEGORY_OPENABLE = "", EXTRA_TITLE = "";
    public Intent(String action) {}
    public Intent(String action, android.net.Uri u) {}
    public Intent addCategory(String c) { return this; }
    public Intent setType(String t) { return this; }
    public Intent putExtra(String k, Object v) { return this; }
    public String getStringExtra(String k) { return null; }
}''',
    'android/database/Cursor.java': '''package android.database;
public interface Cursor extends AutoCloseable {
    boolean moveToFirst(); boolean moveToNext(); int getColumnIndex(String c); boolean isNull(int c); long getLong(int c); String getString(int c); void close();
}''',
    'android/net/Uri.java': '''package android.net;
public class Uri {
    private final String s;
    private Uri(String s) { this.s = s; }
    public static Uri parse(String s) { return new Uri(s); }
    @Override public String toString() { return s; }
}''',
    'android/os/Environment.java': 'package android.os; public class Environment { public static boolean files = true; public static boolean isExternalStorageManager() { return files; } }',
    'android/os/Build.java': 'package android.os; public class Build { public static final String MODEL = "phone"; }',
    'android/os/Looper.java': 'package android.os; public class Looper { public static Looper getMainLooper() { return null; } }',
    'android/os/Handler.java': '''package android.os;
import android.app.Phone;
public class Handler {
    public Handler(Looper l) {}
    public boolean post(Runnable r) { Phone.post(r, 0); return true; }
    public boolean postDelayed(Runnable r, long ms) { Phone.post(r, ms); return true; }
    public void removeCallbacks(Runnable r) { Phone.remove(r); }
}''',
    'android/provider/OpenableColumns.java': 'package android.provider; public class OpenableColumns { public static final String SIZE = ""; }',
    'android/provider/DocumentsContract.java': '''package android.provider;
import android.net.Uri;
public class DocumentsContract {
    public static final String EXTRA_INITIAL_URI = "";
    public static String getTreeDocumentId(Uri u) { return ""; }
    public static Uri buildDocumentUriUsingTree(Uri u, String d) { return u; }
    public static Uri buildChildDocumentsUriUsingTree(Uri u, String d) { return u; }
    public static class Document { public static final String COLUMN_DOCUMENT_ID = "", COLUMN_DISPLAY_NAME = "", COLUMN_MIME_TYPE = "", COLUMN_LAST_MODIFIED = "", MIME_TYPE_DIR = ""; }
}''',
    'android/util/Log.java': 'package android.util; public class Log { public static int w(String t, String m) { return 0; } }',
    'android/view/Gravity.java': 'package android.view; public class Gravity { public static final int CENTER = 0; }',
    'android/view/WindowManager.java': '''package android.view;
public interface WindowManager { class BadTokenException extends RuntimeException { private static final long serialVersionUID = 1; public BadTokenException(String m) { super(m); } } }''',
    'android/view/View.java': '''package android.view;
public class View {
    public interface OnClickListener { void onClick(View v); }
    protected String words = "";
    public View(android.content.Context c) {}
    public String words() { return words; }
    public void setOnClickListener(OnClickListener l) {}
    public void setEnabled(boolean on) {}
}''',
    'android/widget/TextView.java': '''package android.widget;
public class TextView extends android.view.View {
    public TextView(android.content.Context c) { super(c); }
    public void setText(CharSequence s) { words = s.toString(); }
    public void setGravity(int g) {}
    public void setTextIsSelectable(boolean on) {}
}''',
    'android/widget/Button.java': 'package android.widget; public class Button extends TextView { public Button(android.content.Context c) { super(c); } }',
    'android/widget/CheckBox.java': '''package android.widget;
public class CheckBox extends Button {
    public interface OnCheckedChangeListener { void onCheckedChanged(CheckBox b, boolean on); }
    public static final java.util.List<CheckBox> made = new java.util.ArrayList<>();
    private boolean on;
    public CheckBox(android.content.Context c) { super(c); made.add(this); }
    public boolean isChecked() { return on; }
    public void setChecked(boolean x) { on = x; }
    public void setOnCheckedChangeListener(OnCheckedChangeListener l) {}
}''',
    'android/widget/ProgressBar.java': '''package android.widget;
public class ProgressBar extends android.view.View {
    public ProgressBar(android.content.Context c) { super(c); }
    public void setIndeterminate(boolean on) {} public void setMax(int n) {} public void setProgress(int n) {}
}''',
    'android/widget/Toast.java': 'package android.widget; public class Toast { public static final int LENGTH_LONG = 1, LENGTH_SHORT = 0; }',
    'org/json/JSONException.java': 'package org.json; public class JSONException extends Exception { private static final long serialVersionUID = 1; }',
    'org/json/JSONObject.java': 'package org.json; public class JSONObject { public JSONObject put(String k, Object v) throws JSONException { if (k == null) throw new JSONException(); return this; } }',
}

APP = {
    'dev/peanuts/ui/Toasts.java': '''package dev.peanuts.ui;
public final class Toasts {
    public static final class Note { String s; public void show() { android.app.Phone.toasts.add(s); } }
    public static Note makeText(android.content.Context c, CharSequence s, int ms) { Note n = new Note(); n.s = s.toString(); return n; }
}''',
    'dev/peanuts/ui/Sheet.java': '''package dev.peanuts.ui;
import android.app.*;
import android.content.*;
import android.view.View;
import android.widget.TextView;
public class Sheet extends AlertDialog.Builder {
    public static final int LABEL = 0;
    public Sheet(Context c) { super(c); }
    public static class Body extends View {
        private final Context c;
        private final java.util.List<View> all = new java.util.ArrayList<>();
        public Body(Context c) { super(c); this.c = c; }
        @Override public String words() { StringBuilder s = new StringBuilder(); for (View v : all) s.append(v.words()).append(" "); return s.toString().trim(); }
        public TextView text(CharSequence s) { TextView t = new TextView(c); t.setText(s); all.add(t); return t; }
        public TextView note(CharSequence s) { return text(s); }
        public <V extends View> V group(V v) { all.add(v); return v; }
        public <V extends View> V under(V v) { return group(v); }
        public <V extends View> V add(V v, int gap) { return group(v); }
    }
}''',
    'dev/peanuts/ui/Library.java': '''package dev.peanuts.ui;
import android.app.*;
import android.content.*;
import android.os.*;
import android.view.View;
import android.widget.*;
import java.io.File;
import java.util.*;
import java.util.concurrent.CountDownLatch;
/** Build all's check, cut out of Library.java, with one built game whose pack this app has not read yet */
public final class Library {
    static final class LibraryScanner { static final class Title { File base = new File("base"), launch = base, packDir; String titleId = "T", name = "Game"; } }
    static final class Row { LibraryScanner.Title title = new LibraryScanner.Title(); int status() { return READY; } }
    static final class PeanutsPrefs { static boolean hasKeys(Context c) { return true; } static boolean hasFonts(Context c) { return true; } }
    static final class Haptics { enum Word { TICK, REJECT } static void play(View v, Word w) {} }
    static final class PUi {
        static ProgressBar progress(Context c) { return new ProgressBar(c); }
        static AlertDialog.Builder sheet(Activity a, String title, View v) { return new Sheet(a).setTitle(title).setView(v); }
    }
    static final class BuildPipeline {
        static Boolean fitsKnown(Context c, File launch, String id, File pack) { return null; }
        static boolean upToDateKept(Context c, File launch, String id, File pack) { try { reading.await(); } catch (InterruptedException e) { } return false; }
    }
    public static CountDownLatch reading;
    private static final int READY = 0, NO_PROFILE = 1;
    private static final Handler UI = new Handler(Looper.getMainLooper());
    private static final Map<String, Boolean> packFits = new HashMap<>();
    private static final Set<String> packsBuilt = new HashSet<>();
    private final Activity a;
    private final Row row = new Row();
    private volatile Object buildAllRun;
    public Library(Activity a, File pack) { this.a = a; row.title.packDir = pack; }
    public void buildAll() { buildAllAsk(); }
    public static boolean knows(File pack) { return packFits.containsKey(pack.getPath()); }
    private List<Row> rows() { return List.of(row); }
    private boolean isQueuedOrRunning(Row r) { return false; }
    private boolean asksFirst(LibraryScanner.Title t) { return false; }
    private View anchor() { return null; }
    private void buildAllAnswer(List<LibraryScanner.Title> need, List<LibraryScanner.Title> stale, List<String> asks) {
        new Sheet(a).setTitle("Build " + (need.size() + stale.size()) + " game?").setMessage("").show();
    }
@CUT@
}''',
    'dev/peanuts/app/BuildConfig.java': 'package dev.peanuts.app; final class BuildConfig { static final String NX_DMSH_VK_CHAIN = "chain"; }',
    'dev/peanuts/app/R.java': 'package dev.peanuts.app; final class R { static final class color { static final int pn_text = 0; } }',
    'dev/peanuts/app/MainActivity.java': '''package dev.peanuts.app;
public final class MainActivity extends android.app.Activity {
    static MainActivity library;   // the screen Home's library belongs to (Library.fill)
    boolean needAccess() { return false; }
    void pickFolder(int request, String s) {}
    void refresh() { library = this; }
@CUT@
}''',
    'dev/peanuts/app/Ui.java': '''package dev.peanuts.app;
import android.app.*;
import android.view.View;
import android.widget.*;
import dev.peanuts.ui.Sheet;
final class Ui {
    enum Kind { TONAL }
    static Sheet explain(Activity a, CharSequence title, CharSequence message, CharSequence detail) {
        Sheet.Body box = new Sheet.Body(a);
        box.text(message);
        Sheet s = new Sheet(a);
        s.setTitle(title).setView(box);
        return s;
    }
    static Sheet sheet(Activity a, CharSequence title, View v) { Sheet s = new Sheet(a); s.setTitle(title).setView(v); return s; }
    static void confirmDanger(Activity a, String title, CharSequence message, String yes, Runnable r) {
        new Sheet(a).setTitle(title).setMessage(message).setPositiveButton(yes, (d, w) -> r.run()).setNegativeButton("Cancel", null).show();
    }
    static TextView text(Activity a, CharSequence s, float size, int color, int weight) { TextView t = new TextView(a); t.setText(s); return t; }
    static View section(Activity a, CharSequence s) { return text(a, s, 0, 0, 0); }
    static View button(Activity a, CharSequence s, Kind k, View.OnClickListener l) { return text(a, s, 0, 0, 0); }
@CUT@
}''',
    'dev/peanuts/app/Game.java': '''package dev.peanuts.app;
import java.util.*;
final class Game {
    final String titleId, name, gameDir, packDir;
    static List<Game> list = new ArrayList<>();
    Game(String id, String name, String gameDir, String packDir) { titleId = id; this.name = name; this.gameDir = gameDir; this.packDir = packDir; }
    static List<Game> load(android.content.Context c) { return new ArrayList<>(list); }
    static void save(android.content.Context c, List<Game> l) { list = new ArrayList<>(l); }
}''',
    'dev/peanuts/app/Prefs.java': '''package dev.peanuts.app;
import java.io.File;
import java.util.*;
final class Prefs {
    private static final Map<String, String> m = new HashMap<>();
    static String folder(android.content.Context c, String k) { return m.get(k); }
    static void folder(android.content.Context c, String k, String v) { m.put(k, v); }
    static File backupsDir(File game, String id) { return new File(game.getParentFile(), "save-backups/" + id); }
    static File oldSaveDefault(File game, String id) { return new File(game.getParentFile(), "saves-test/" + id); }
}''',
    'dev/peanuts/app/Folders.java': '''package dev.peanuts.app;
import android.content.Context;
import java.io.File;
import java.util.List;
final class Folders {
    static File save(Context c, Game g) { return AppStorage.save(c, g.titleId); }
    static String saveId(Game g) { return g.titleId; }
    static String sharedNote(Context c, Game g) { return ""; }
    static String pickedPack(Context c, String id) { return Prefs.folder(c, "pack_" + id); }
    static void pickedPack(Context c, String id, String p) { Prefs.folder(c, "pack_" + id, p); }
@CUT@
}''',
    'dev/peanuts/app/AppStorage.java': '''package dev.peanuts.app;
import android.content.Context;
import java.io.File;
final class AppStorage {
    static File root(Context c) { return new File(android.app.Phone.dir, "app"); }
    static File packs(Context c) { return new File(root(c), "packs"); }
    static File pack(Context c, String id) { return new File(packs(c), id); }
    static File save(Context c, String id) { return new File(root(c), "saves/" + id); }
    static File appSave(Context c, String id) { return save(c, id); }
    static File defaultSaveDir(Context c, String id) { return null; }
}''',
    'dev/peanuts/app/Users.java': '''package dev.peanuts.app;
import java.io.File;
final class Users {
    static final class User { final String uid, name; User(String uid, String name) { this.uid = uid; this.name = name; } }
    static File saveDir(File base, String uid) { return new File(base.getParentFile(), base.getName() + "_" + uid); }
}''',
    'dev/peanuts/app/UserSaves.java': '''package dev.peanuts.app;
import android.content.Context;
import android.widget.Toast;
import dev.peanuts.ui.Toasts;
import java.io.*;
import java.util.*;
final class UserSaves {
    static final class Who { String uid = "1", name = "Anna", said = "Anna"; boolean removed; }
    static File save(Context c, Game g) { return Folders.save(c, g); }
    static boolean ready(MainActivity a, Game g, String what) { return true; }
    static boolean several(Context c, Game g) { return false; }
    static boolean removed(Context c, Game g) { return false; }
    static String saveOf(Context c, Game g, String what) { return "the " + what; }
    static String noSave(Context c, Game g) { return "No save"; }
    static String yours(Context c, Game g) { return "Your save"; }
    static String forWhom(Context c, Game g) { return ""; }
    static String deleteNote(Context c, Game g) { return ""; }
    static String restoreNote(Context c, Game g, File from) { return ""; }
    static String label(Context c, Game g, SaveStore.Backup b) { return ""; }
    static String zipName(Context c, Game g, String stamp) { return stamp + ".zip"; }
    static Comparator<SaveStore.Backup> order(Context c, Game g) { return (x, y) -> y.name.compareTo(x.name); }
    static Object locked(Context c, Game g, File target, SaveUi.Work w) throws IOException { return w.run(); }
    static void changed(MainActivity a, Game g) {}
    static void copy(MainActivity a, Game g, File from) { confirmCopy(a, g, new Who(), from, new Users.User("2", "Ben")); }
@CUT@
}''',
    'dev/peanuts/app/Pack.java': '''package dev.peanuts.app;
import java.io.*;
final class Pack {
    final File dir;
    Pack(File dir) { this.dir = dir; }
    static Pack read(File dir) throws IOException { if (!new File(dir, "pack.tsv").isFile()) throw new IOException("no pack.tsv"); return new Pack(dir); }
    static String libraryProblem(File p, String id) { return null; }
    static File playableLibrary(File p, String id) { return p; }
    static File legacyLibrary(File p, String id) { return p; }
}''',
    'dev/peanuts/app/PackCheck.java': '''package dev.peanuts.app;
final class PackCheck { static String bad; static String blocking(android.content.Context c, Pack p, java.io.File game) { return bad; } }''',
    'dev/peanuts/app/PackZip.java': '''package dev.peanuts.app;
import java.io.*;
import java.nio.file.*;
import java.util.*;
final class PackZip {
    static final long COPY_SPARE = 0;
    static File copyToCache(InputStream in, File cache, long known, long spare) throws IOException { throw new IOException("not used"); }
    static File export(File pack, File to) throws IOException { if (!to.isDirectory()) throw new IOException("no such folder"); return Files.write(to.toPath().resolve("pack.zip"), new byte[] {1}).toFile(); }
    static Pack stage(File from, File packs, String id) throws IOException {
        File part = new File(packs, id + ".part");
        if (!part.mkdirs()) throw new IOException("cannot make " + part);
        Files.copy(new File(from, "pack.tsv").toPath(), new File(part, "pack.tsv").toPath());
        return new Pack(part);
    }
    static void swapIn(File part, File target) throws IOException { Files.move(part.toPath(), target.toPath()); }
    static TreeMap<String, File> files(File d) throws IOException {
        TreeMap<String, File> m = new TreeMap<>();
        try (java.util.stream.Stream<Path> s = Files.walk(d.toPath())) { s.filter(Files::isRegularFile).forEach(p -> m.put(d.toPath().relativize(p).toString(), p.toFile())); }
        return m;
    }
}''',
    'dev/peanuts/app/Nup.java': '''package dev.peanuts.app;
final class Nup { static java.security.MessageDigest sha256() { try { return java.security.MessageDigest.getInstance("SHA-256"); } catch (java.security.NoSuchAlgorithmException e) { throw new IllegalStateException(e); } } }''',
    'dev/peanuts/app/Job.java': '''package dev.peanuts.app;
import java.io.File;
final class Job {
    static File remembered(android.content.Context c) { return null; }
    static Job read(File f) { return null; }
    File pack() { return null; } String state() { return ""; } String statusText(boolean b) { return ""; }
}''',
    'dev/peanuts/app/PathUtil.java': 'package dev.peanuts.app; final class PathUtil { static String documentToPath(android.net.Uri u) { return u.toString(); } }',
    'dev/peanuts/app/GameCopy.java': 'package dev.peanuts.app; final class GameCopy { static boolean running() { return false; } }',
    'dev/peanuts/app/Updater.java': 'package dev.peanuts.app; final class Updater { static java.io.File pending() { return null; } }',
    'dev/peanuts/app/Profile.java': 'package dev.peanuts.app; final class Profile { String titleId; static java.util.List<Profile> all() { return new java.util.ArrayList<>(); } }',
    'dev/peanuts/app/SiteUpload.java': 'package dev.peanuts.app; final class SiteUpload { static void kick(android.content.Context c) {} }',
    'dev/peanuts/app/SiteApi.java': '''package dev.peanuts.app;
import java.io.IOException;
import java.util.*;
final class SiteApi {
    interface Signer { byte[] sign(byte[] m) throws Exception; }
    static int start = 200;
    static class Reply {
        final int code; final Map<String, Object> json;
        Reply(int code, Map<String, Object> json) { this.code = code; this.json = json; }
        String str(String k) { Object v = json.get(k); return v instanceof String ? (String) v : ""; }
        String word() { return str("code"); }
        String error() { return str("error"); }
    }
    Reply call(String method, String path, String token, Signer s, byte[] body, String type, Map<String, String> headers) throws IOException {
        if (path.endsWith("/start")) return new Reply(start, Map.of("nonce", "n", "device_code", "d", "user_code", "ABCD", "interval", 3L));
        return new Reply(200, path.endsWith("/token") ? Map.of("token", "t") : Map.of());
    }
}''',
    'dev/peanuts/app/SiteLink.java': '''package dev.peanuts.app;
import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.*;
import android.util.Log;
import android.view.Gravity;
import android.widget.TextView;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.json.*;
final class SiteLink {
    static final String TAG = "site";
    static final Handler UI = new Handler(Looper.getMainLooper());
    static SiteApi api(Context c) { return new SiteApi(); }
    static Map<String, Object> attest(Context c, String uid, String code, String nonce) throws Exception { if (uid == null) throw new Exception(); return new HashMap<>(); }
    static void write(Context c, String uid, JSONObject o) throws IOException { if (uid == null) throw new IOException(); }
    static void forget(Context c, String uid) {}
    static void refresh(Context c, String uid) {}
    static void syncDevice(Context c, String uid, boolean now) throws IOException { if (uid == null) throw new IOException(); }
    static String rowText(Context c, String uid) { return "Linked"; }
@CUT@
}''',
}

CASES = '''package dev.peanuts.app;
import android.app.*;
import android.net.Uri;
import android.os.Environment;
import dev.peanuts.ui.Library;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.function.BooleanSupplier;
public final class Cases {
    interface Step { void run() throws Exception; }
    static MainActivity a;
    static Game g;
    static boolean again;
    static int n;
    static final int YES = AlertDialog.BUTTON_POSITIVE;

    static File file(String rel) throws IOException {
        File f = new File(Phone.dir, rel);
        f.getParentFile().mkdirs();
        return Files.write(f.toPath(), new byte[] {1, 2, 3}).toFile();
    }
    static AlertDialog top() { return a.windows.get(a.windows.size() - 1); }

    /** The work has started. The screen is made again under it or not, then the main thread goes on until no thread of the app is left */
    static void end() throws Exception { end(Phone::idle); }
    static void end(BooleanSupplier until) throws Exception {
        if (again) {
            a.destroy();
            a = new MainActivity();
            a.refresh();   // its own Home
        }
        Phone.run(until);
    }

    /** One line: what became of the process, what the player is told and where, and the state the end of the work leaves */
    static void show(String name, String state) {
        String told = a.windows.isEmpty() ? Phone.toasts.isEmpty() ? "nothing" : "toast: " + Phone.toasts.get(Phone.toasts.size() - 1) : "screen: " + (top().title.isEmpty() ? "" : top().title + ". ") + top().text();
        System.out.println(name + "\\t" + (again ? "again" : "kept") + "\\t" + (Phone.crash == null ? "runs" : "ended by " + Phone.crash.getClass().getSimpleName()) + "\\t" + state + "\\t"
                + told.replace('\\n', ' '));
    }

    static void one(String name, Step s) throws Exception {
        for (boolean made : new boolean[] {false, true}) {
            again = made;
            Phone.restart();
            Environment.files = true;
            PackCheck.bad = null;
            SiteApi.start = 200;
            String id = String.format("%016X", ++n);
            Phone.dir = new File(Phone.dir.getParentFile(), id);
            file("Switch2/game/main");
            file("app/saves/" + id + "/save.dat");
            file("old pack/pack.tsv");
            g = new Game(id, "Game", new File(Phone.dir, "Switch2/game").getPath(), new File(Phone.dir, "old pack").getPath());
            Game.list = new ArrayList<>(List.of(g));
            Prefs.folder(null, "pack_" + id, g.packDir);
            MainActivity.library = a = new MainActivity();
            s.run();
        }
    }

    static String packState() {
        Game x = Game.list.get(0);
        return "the game uses the " + (x.packDir.equals(AppStorage.pack(a, g.titleId).getPath()) ? "new" : "old") + " pack, picked folder " + (Folders.pickedPack(a, g.titleId) == null ? "let go" : "kept")
                + ", Home's library on the " + (MainActivity.library == a ? "live" : "dead") + " screen";
    }
    static void importPack() throws Exception {
        file("from/pack.tsv");
        PackUi.importPick(a, g);
        top().press(1);   // A pack folder
        PackUi.activityResult(a, PackUi.PICK_IMPORT_DIR, new File(Phone.dir, "from"));
        end();
    }
    static File zip() throws Exception {   // a save as Back up saves exports it
        Environment.files = false;
        File z = new File(Phone.dir, "save.zip"), from = file("zipped/save.dat").getParentFile();
        try (OutputStream o = new FileOutputStream(z)) { SaveZip.write(SaveStore.backup(from, new File(Phone.dir, "made"), "20260101-000000").dir, o); }
        return z;
    }
    static String staged() { String[] l = new File(AppStorage.root(a), "save-import").list(); return "the unpacked copy is " + (l == null || l.length == 0 ? "removed" : "kept"); }

    public static void main(String[] args) throws Exception {
        Phone.dir = new File(args[0], "x");
        one("export pack", () -> {
            File to = file("out/x").getParentFile();
            PackUi.exportPick(a, g);
            PackUi.activityResult(a, PackUi.PICK_EXPORT, to);
            end();
            show("export pack", "zip " + (new File(to, "pack.zip").isFile() ? "written" : "missing"));
        });
        one("export pack, refused", () -> {
            PackUi.exportPick(a, g);
            PackUi.activityResult(a, PackUi.PICK_EXPORT, new File(Phone.dir, "none"));
            end();
            show("export pack, refused", "-");
        });
        one("import pack", () -> { importPack(); show("import pack", packState()); });
        one("import pack, refused", () -> { PackCheck.bad = "it is for another build of the game"; importPack(); show("import pack, refused", packState()); });
        one("back up save", () -> {
            SaveUi.backup(a, g);
            end();
            show("back up save", SaveStore.list(SaveUi.backups(g)).size() + " backup");
        });
        one("back up save as a zip", () -> {
            Environment.files = false;
            SaveUi.backup(a, g);
            SaveUi.documentResult(a, SaveUi.CREATE_EXPORT, Uri.parse(new File(Phone.dir, "out.zip").getPath()));
            end();
            show("back up save as a zip", SaveStore.list(SaveUi.appBackups(a, g)).size() + " backup");
        });
        one("delete save", () -> {
            SaveUi.delete(a, g);
            top().press(YES);
            end();
            show("delete save", "save " + (SaveStore.hasFiles(Folders.save(a, g)) ? "there" : "gone"));
        });
        one("import save: read", () -> {
            File z = zip();
            SaveUi.importPick(a, g);
            top().press(0);   // A .zip
            SaveUi.documentResult(a, SaveUi.PICK_IMPORT_ZIP, Uri.parse(z.getPath()));
            end();
            show("import save: read", staged());
        });
        one("import save: restore", () -> {
            File z = zip();
            boolean made = again;
            again = false;
            SaveUi.importPick(a, g);
            top().press(0);
            SaveUi.documentResult(a, SaveUi.PICK_IMPORT_ZIP, Uri.parse(z.getPath()));
            end();   // the question
            again = made;
            top().press(YES);
            end();
            show("import save: restore", staged());
        });
        one("copy save to a user, failed", () -> {
            File from = file("app/saves/other/save.dat").getParentFile();
            UserSaves.copy(a, g, from);
            SaveStore.deleteTree(from);
            top().press(YES);
            end();
            show("copy save to a user, failed", "-");
        });
        one("storage: look", () -> { StorageUi.dialog(a); end(); show("storage: look", "-"); });
        one("storage: remove", () -> {
            boolean made = again;
            again = false;
            Game.list.clear();
            File old = file("app/packs/0100000000000001/pack.tsv").getParentFile();
            StorageUi.dialog(a);
            end();
            again = made;
            for (android.widget.CheckBox b : android.widget.CheckBox.made) b.setChecked(true);
            top().press(YES);   // Remove ticked
            top().press(YES);   // Remove
            end();
            show("storage: remove", "the unused pack is " + (old.exists() ? "there" : "gone"));
        });
        one("build all: check", () -> {
            File pack = new File(Phone.dir, "pack");
            Library.reading = new java.util.concurrent.CountDownLatch(1);
            new Library(a, pack).buildAll();
            MainActivity first = a;
            Phone.run(() -> !first.windows.isEmpty());   // the check's own dialog
            Runnable read = Library.reading::countDown;
            Phone.post(read, 0);
            end();
            show("build all: check", "the check's answer is " + (Library.knows(pack) ? "kept" : "lost"));
        });
        one("link: asking for a code", () -> {
            SiteLink.link(a, "u", null, () -> {});
            if (again) end();
            else end(() -> top().title.startsWith("Link to"));
            show("link: asking for a code", "-");
            if (!again) { top().press(AlertDialog.BUTTON_NEGATIVE); Phone.run(Phone::idle); }   // Cancel ends its polling
        });
        one("link: refused", () -> { SiteApi.start = 503; SiteLink.link(a, "u", null, () -> {}); end(); show("link: refused", "-"); });
        one("link: approved", () -> {
            boolean[] done = {false};
            SiteLink.link(a, "u", null, () -> done[0] = true);
            Phone.run(() -> top().title.startsWith("Link to"));
            end();
            show("link: approved", "what waited for the link " + (done[0] ? "ran" : "did not run"));
        });
    }
}'''


def run(d):
    files = {**ANDROID, **APP, 'dev/peanuts/app/Cases.java': CASES}
    cuts = {
        'dev/peanuts/app/Ui.java': cut('app/Ui.java', 'static void closeWait(', 'static void result(', optional=True),
        'dev/peanuts/app/MainActivity.java': cut('app/MainActivity.java', 'void error(String msg)'),
        'dev/peanuts/app/Folders.java': cut('app/Folders.java', 'static void setPack('),
        'dev/peanuts/app/UserSaves.java': cut('app/UserSaves.java', 'private static void confirmCopy('),
        'dev/peanuts/app/SiteLink.java': cut('app/SiteLink.java', 'static String why(', 'static void link(', 'private static void code(', 'private static long num('),
        'dev/peanuts/ui/Library.java': cut('ui/Library.java', 'private void buildAllAsk()', 'static final long BUILD_ALL_SHEET_MS', 'static String checkingText('),
    }
    src = Path(d) / 'src'
    for rel, body in files.items():
        f = src / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(body.replace('@CUT@', cuts.get(rel, '')), encoding='utf-8')
    java = [str(src / rel) for rel in files] + [str(SRC / 'app' / f'{n}.java') for n in AS_IS]
    out = str(Path(d) / 'out')
    r = subprocess.run(['javac', '-encoding', 'UTF-8', '-nowarn', '-d', out, *java], capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(r.stdout + r.stderr)
    r = subprocess.run(['java', '-cp', out, 'dev.peanuts.app.Cases', d], capture_output=True, text=True, timeout=300)
    if r.returncode:
        raise AssertionError(r.stdout + r.stderr)
    rows = [line.split('\t') for line in r.stdout.splitlines()]
    return {(name, screen): (process, state, told) for name, screen, process, state, told in rows}


NEW = "the game uses the new pack, picked folder let go, Home's library on the live screen"
OLD = "the game uses the old pack, picked folder kept, Home's library on the live screen"
# the end of the work: the state it leaves, what the player is told on the screen kept, and once the screen was made again
WANT = {
    'export pack': ('zip written', 'screen: Pack exported. ', 'toast: Pack exported. '),
    'export pack, refused': ('-', 'screen: No pack was exported: no such folder', 'toast: No pack was exported: no such folder'),
    'import pack': (NEW, 'screen: Pack imported. ', 'toast: Pack imported. '),
    'import pack, refused': (OLD, 'screen: Pack not imported. It is for another build', 'toast: Pack not imported. It is for another build'),
    'back up save': ('1 backup', 'screen: Saves backed up. ', 'toast: Saves backed up. '),
    'back up save as a zip': ('1 backup', 'screen: Saves backed up. ', 'toast: Saves backed up. '),
    'delete save': ('save gone', 'screen: Save data deleted. ', 'toast: Save data deleted. '),
    'import save: read': ('the unpacked copy is kept', 'screen: Restore the save?. ', 'toast: Not imported. The screen changed'),
    'import save: restore': ('the unpacked copy is removed', 'toast: Restored 1 files', 'toast: Restored 1 files'),
    'copy save to a user, failed': ('-', "screen: Not copied. Ben's save is as it was", "toast: Not copied. Ben's save is as it was"),
    'storage: look': ('-', 'screen: Storage. ', 'nothing'),
    'storage: remove': ('the unused pack is gone', 'screen: 3 B freed.', 'nothing'),
    'build all: check': ("the check's answer is kept", 'screen: Build 1 game?', 'nothing'),
    'link: asking for a code': ('-', 'screen: Link to peanuts-native.dev. ', 'toast: Link. The screen changed'),
    'link: refused': ('-', 'screen: Link. Linking is not available', 'toast: Link. Linking is not available'),
    'link: approved': ('what waited for the link ran', 'toast: Linked', 'toast: Linked'),
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ScreenMadeAgain(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            cls.got = run(d)

    def check(self, name, screen, state, told):
        process, was, said = self.got[name, screen]
        self.assertEqual(f'the app {process}; {was}; {said[:len(told)]}', f'the app runs; {state}; {told}')

    def test_every_case_ran(self):
        self.assertEqual(set(self.got), {(name, screen) for name in WANT for screen in ('kept', 'again')})

    def test_on_the_screen_that_started_it(self):
        for name, (state, told, _) in WANT.items():
            with self.subTest(name):
                self.check(name, 'kept', state, told)

    def test_the_screen_was_made_again_meanwhile(self):
        for name, (state, _, told) in WANT.items():
            with self.subTest(name):   # an import has nobody to ask then: the copy it unpacked goes
                self.check(name, 'again', 'the unpacked copy is removed' if name == 'import save: read' else state, told)


if __name__ == '__main__':
    unittest.main()
