"""The versions the library works with for a game played from its NSP or XCI files (GitHub issue #3879). Its direct folder has the update's version, so the scan keeps
two apart: the base game's (LibraryScanner.baseVersion; -1, not known, when the base file is not in the library's folders, never the update's), and the one a build
without an update file in the library makes (versionWithoutUpdate: the folder's, whose update a rebuild keeps, unless No update was chosen).

The real LibraryScanner scans made-up files here on a JVM. What it asks Android, the settings and the importer are stand-ins: the importer's answer for a file is
"kind,version;..." in place of its JSON. The source checks say that the game page, Home and Build all use the two."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

PN = Path(__file__).resolve().parents[1] / 'app/src/main/java/dev/peanuts'
REAL = [PN / p for p in ('ui/LibraryScanner.java', 'ui/LibraryWalk.java', 'build/NspDirect.java', 'build/FileChoice.java', 'build/Reimport.java', 'build/Compressed.java')]

FILES = {
    'android/content/Context.java': '''package android.content;
public class Context {
    final java.io.File dir;
    public Context(java.io.File dir) { this.dir = dir; }
    public Context getApplicationContext() { return this; }
    public java.io.File getFilesDir() { return dir; }
}''',
    'android/util/Log.java': '''package android.util;
public final class Log {
    public static int w(String t, String m) { System.err.println(m); return 0; }
    public static int i(String t, String m) { return 0; }
}''',
    'android/graphics/Bitmap.java': '''package android.graphics;
public class Bitmap {
    public enum CompressFormat { PNG }
    public boolean compress(CompressFormat f, int q, java.io.OutputStream o) { return false; }
    public void recycle() {}
}''',
    'android/graphics/BitmapFactory.java': '''package android.graphics;
public class BitmapFactory {
    public static class Options { public boolean inJustDecodeBounds; public int outWidth, outHeight; }
    public static Bitmap decodeByteArray(byte[] b, int at, int n) { return null; }
    public static Bitmap decodeByteArray(byte[] b, int at, int n, Options o) { return null; }
}''',
    'org/json/JSONException.java': 'package org.json; public class JSONException extends Exception {}',
    'org/json/JSONArray.java': '''package org.json;
public class JSONArray {
    final String[] titles;
    public JSONArray(String s) throws JSONException { titles = s.split(";"); }
    public int length() { return titles.length; }
    public JSONObject optJSONObject(int i) { return new JSONObject(titles[i].split(",")); }
}''',
    'org/json/JSONObject.java': '''package org.json;
public class JSONObject {
    final String[] v;
    JSONObject(String[] v) { this.v = v; }
    public JSONObject() { v = null; }
    public JSONObject(String s) throws JSONException { v = null; }
    public int optInt(String k, int d) { return Integer.parseInt(v[0]); }
    public long optLong(String k, long d) { return k.equals("version") ? Long.parseLong(v[1]) : d; }
    public String optString(String k) { return k.equals("title_id") ? v[0].equals("0") ? "0100AAAA00010000" : "0100AAAA00010800" : ""; }
    public String optString(String k, String d) { return k.equals("app_id") ? "0100AAAA00010000" : d; }
    public java.util.Iterator<String> keys() { return java.util.Collections.emptyIterator(); }
    public JSONArray optJSONArray(String k) { return null; }
    public JSONObject put(String k, Object o) throws JSONException { return this; }
}''',
    'dev/peanuts/app/DumpLayout.java': '''package dev.peanuts.app;
public final class DumpLayout {
    public static boolean plainNsp(java.io.File f) { return false; }
    public static long snapshotBuild(java.io.File f) { return -1; }
}''',
    'dev/peanuts/app/Profile.java': '''package dev.peanuts.app;
import java.util.*;
public final class Profile {
    public static long[] known = {};   // the game's builds in this app
    static Profile of(String id) { return new Profile(); }
    Map<Long, Map<String, String>> buildMap() { Map<Long, Map<String, String>> m = new TreeMap<>(); for (long v : known) m.put(v, Collections.emptyMap()); return m; }
    String display(long v) { return v == 0 ? "1.0.0" : "1.1.0"; }
}''',
    'dev/peanuts/PeanutsPrefs.java': '''package dev.peanuts;
import android.content.Context;
import java.io.File;
import java.util.*;
public final class PeanutsPrefs {
    public static File library;
    public static long take = -1;
    public static List<File> roots(Context c) { return Collections.singletonList(library); }
    public static String chosenUpdate(Context c, String id) { return null; }
    public static List<String> chosenDlc(Context c, String id) { return Collections.emptyList(); }
    public static long takeUpdate(Context c, String id) { return take; }
    public static File homeFor(Context c, File f) { return library; }
    public static List<File> buildGameDirs(Context c, String id) { return Collections.emptyList(); }
    public static File iconsDir(Context c) { return c.getFilesDir(); }
}''',
    'dev/peanuts/build/Importer.java': '''package dev.peanuts.build;
final class Importer {
    static final String CLASS = "none";
    static String lastError() { return ""; }
}''',
    'dev/peanuts/ui/Ports.java': '''package dev.peanuts.ui;
import android.content.Context;
import java.io.File;
import java.util.*;
final class ImporterPort {
    static final Map<String, String> HOLDS = new HashMap<>();   // a file's name: "kind,version;..."
    static ImporterPort get() { return new ImporterPort(); }
    static boolean ensureKeys(Context c) { return true; }
    boolean available() { return true; }
    String probe(String path) { return HOLDS.get(new File(path).getName()); }
    String lastError() { return ""; }
    int icon(String path, String id, String out) { return -1; }
}
final class CompanionPort { static Map<String, String> names(Context c) { return Collections.emptyMap(); } }
final class GamePictures { static File gameIcon(Context c, String id) { return null; } }
final class NupIcon {
    static File beside(File nup) { return nup; }
    static boolean copyPng(File from, File to) throws java.io.IOException { return false; }
    static byte[] inside(File nup) throws java.io.IOException { return null; }
    static boolean keep(File nup, File icon) throws java.io.IOException { return false; }
}
final class Upstream {
    static final class Entry { String titleId, name, gameDir, packDir; boolean ready; }
    static final class NupPkg { int kind, flags; String titleId; long version; }
    static List<Entry> games(Context c) { return Collections.emptyList(); }
    static Map<String, String> profiles() { return Collections.singletonMap(VersionsTest.ID, "The Game"); }
    static String titleIdOf(File f) { return VersionsTest.ID; }
    static List<NupPkg> nupPackages(File f) { return Collections.emptyList(); }
    static boolean otherProgram(String a, String b, String path) { return false; }
}''',
    'dev/peanuts/ui/VersionsTest.java': '''package dev.peanuts.ui;
import dev.peanuts.PeanutsPrefs;
import dev.peanuts.app.Profile;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
public final class VersionsTest {
    static final String ID = "0100AAAA00010000";
    static final long UPDATE = 65536;
    static File tmp;
    static int games, checks;

    static File file(File dir, String name, String holds) throws Exception {
        dir.mkdirs();
        File f = new File(dir, name);
        Files.write(f.toPath(), new byte[] {1});
        ImporterPort.HOLDS.put(name, holds);
        return f;
    }

    /** A library folder of its own with the game built from base and update (null: none) as a direct folder; the files in the library are made by the caller */
    static File library() { return PeanutsPrefs.library = new File(tmp, "library" + ++games); }

    static void built(File base, File update) throws Exception {
        File d = new File(PeanutsPrefs.library, "The Game/direct"), code = new File(d, update == null ? "base/exefs" : "updates/" + UPDATE + "/exefs");
        code.mkdirs();
        Files.write(new File(code, "main").toPath(), new byte[] {1});
        if (base != null) Files.write(new File(d, "nsp-direct.tsv").toPath(), ("format\\t1\\ntitle_id\\t" + ID + "\\nversion\\t" + (update == null ? 0 : UPDATE) + "\\nbase\\t" + base
                + "\\n" + (update == null ? "" : "update\\t" + update + "\\n")).getBytes(StandardCharsets.UTF_8));
    }

    /** What the scan says with this choice (-1: none made, 0: No update), for an app that knows the version `known` of the game only */
    static void check(String what, long take, long known, long base, long without, LibraryScanner.VersionState state) {
        PeanutsPrefs.take = take;
        Profile.known = new long[] {known};
        android.content.Context c = new android.content.Context(tmp);
        java.util.List<LibraryScanner.Title> all = new LibraryScanner(c).scan();
        if (all.size() != 1) throw new AssertionError(what + ": " + all.size() + " games");
        LibraryScanner.Title t = all.get(0);
        String got = LibraryScanner.baseVersion(t) + " " + LibraryScanner.versionWithoutUpdate(c, t) + " " + t.versionState, want = base + " " + without + " " + state;
        if (!got.equals(want)) throw new AssertionError(what + (take == 0 ? ", No update" : "") + ", the app knows " + known + ": got " + got + ", want " + want);
        if (!t.originals.isEmpty()) throw new AssertionError(what + ": the files a direct game reads are never offered by Free up space");
        checks++;
    }

    public static void main(String[] a) throws Exception {
        tmp = new File(a[0]);
        LibraryScanner.VersionState good = LibraryScanner.VersionState.RECOMMENDED, untested = LibraryScanner.VersionState.UNSUPPORTED, unknown = LibraryScanner.VersionState.UNKNOWN;
        File away = new File(tmp, "away");   // not one of the library's folders
        File awayBase = file(away, "away-base.nsp", "0,0"), awayUpdate = file(away, "away-update.nsp", "1," + UPDATE);

        String what = "a base and an update file";
        library();
        built(file(PeanutsPrefs.library, "base.nsp", "0,0"), file(PeanutsPrefs.library, "update.nsp", "1," + UPDATE));
        check(what, -1, UPDATE, 0, UPDATE, good);
        check(what, 0, UPDATE, 0, 0, untested);
        check(what, 0, 0, 0, 0, good);

        what = "one XCI with the game and its update";
        library();
        File both = file(PeanutsPrefs.library, "both.xci", "0,0;1," + UPDATE);
        built(both, both);
        check(what, -1, UPDATE, 0, UPDATE, good);
        check(what, 0, UPDATE, 0, 0, untested);
        check(what, 0, 0, 0, 0, good);

        what = "the base file is not in the library";
        library();
        built(awayBase, file(PeanutsPrefs.library, "update.nsp", "1," + UPDATE));
        check(what, -1, UPDATE, -1, UPDATE, good);
        check(what, 0, UPDATE, -1, -1, unknown);
        check(what, 0, 0, -1, -1, unknown);

        what = "the update file is not in the library";   // a rebuild keeps it: BuildService.stepImport takes the folder's own
        library();
        built(file(PeanutsPrefs.library, "base.nsp", "0,0"), awayUpdate);
        check(what, -1, UPDATE, 0, UPDATE, good);
        check(what, -1, 0, 0, UPDATE, untested);
        check(what, 0, UPDATE, 0, 0, untested);
        check(what, 0, 0, 0, 0, good);

        what = "a game without an update";
        library();
        built(file(PeanutsPrefs.library, "base.nsp", "0,0"), null);
        check(what, -1, 0, 0, 0, good);
        check(what, -1, UPDATE, 0, 0, untested);

        what = "a dump folder with an update";   // no direct folder: its update is part of it, as before
        library();
        built(null, awayUpdate);
        check(what, -1, UPDATE, UPDATE, UPDATE, good);
        check(what, 0, UPDATE, UPDATE, UPDATE, good);
        System.out.println("ok " + checks);
    }
}''',
}


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class Jvm(unittest.TestCase):
    def test_the_scan(self):
        with tempfile.TemporaryDirectory(prefix='direct_versions_') as tmp:
            d = Path(tmp); src = []
            for rel, text in FILES.items():
                p = d / 'src' / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding='utf-8'); src.append(str(p))
            c = subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(d / 'out'), *map(str, REAL), *src], capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, 'a class of the app that LibraryScanner uses since needs its stand-in in FILES:\n' + c.stderr)
            (d / 'run').mkdir()
            r = subprocess.run(['java', '-cp', str(d / 'out'), 'dev.peanuts.ui.VersionsTest', str(d / 'run')], capture_output=True, text=True, timeout=120)
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok 17'), r.stderr)


class Wiring(unittest.TestCase):
    def test_who_asks_for_which(self):
        g = (PN / 'ui/GameSheet.java').read_text(encoding='utf-8')
        self.assertIn('(base < 0 ? "version not known" : versionWords(base) + stateWord(base))', g, "the Update list's No update")
        self.assertIn('b.isDirect() ? LibraryScanner.baseVersion(title) : b.version;', g, "the Base card's title")
        self.assertIn('chosenUpdate.version : LibraryScanner.versionWithoutUpdate(a, title);', g, "the page's version check")
        self.assertIn('chosen.version : LibraryScanner.versionWithoutUpdate(a, t);', g, 'Build all asks as the page does')
        self.assertIn('long own = LibraryScanner.versionWithoutUpdate(a, t);', (PN / 'ui/Library.java').read_text(encoding='utf-8'), 'what Home says was found')
        svc = (PN / 'build/BuildService.java').read_text(encoding='utf-8')
        self.assertIn('else if (cur.update != null && cur.update.isFile()) desired.add(cur.update);', svc, 'a rebuild keeps the update the direct folder reads')


if __name__ == '__main__':
    unittest.main()
