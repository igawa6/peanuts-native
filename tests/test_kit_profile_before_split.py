"""A game that only a .pnk kit adds: the split's own decoder has the game's profile (GitHub #4125, Batman: Arkham City).

The decoder is the game's own code, run by the app's generic host in a worker process, and that host ends at once without a profile.bin (engine/host/main.c
host_preload). The APK has none for such a game: a build makes it from the kit's game.tsv (pack_android.py --own-profile). Only the last step did, so the decoder,
which the split starts two steps earlier, never had one: not in the first build and not in a Retry.

Real code: PackService's rewrite arguments, the profile part of its steps' environment and what it does before it goes on with a job (cut out of the file, as it
cannot be built without Android), GenericProfile and PnkStore (whole), pack_android.py with those arguments, shader_split.py's oodle with that environment, the
worker command, host_preload's profile block and profile_rt.c. The test's own: the APK, the kit, the game files, the rewriter (it copies the code) and the decoder
behind the host, which answers with the name in the profile it has loaded."""
import hashlib
import json
import os
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from test_pnk_importer import ORG_JSON_ARRAY_JAVA, ORG_JSON_EXCEPTION, ORG_JSON_OBJECT_JAVA, ORG_JSON_SHIM  # noqa: E402

JAVA = ROOT / 'app/src/main/java/dev/peanuts'
SERVICE = ROOT / 'app/src/ondevice/java/dev/peanuts/app/PackService.java'
GEN = ROOT / 'engine/peanuts/profile/gen_runtime_profile.py'
KIT, APK = '0100BBBB00002000', '0100CCCC00003000'   # a game only the kit has, and one the APK has too
NAMES = {KIT: 'Kit Game', APK: 'App Game'}
STREAM = b'\x8c\x06' + bytes(range(1, 31))   # an Oodle stream by its first bytes, 64 bytes when decoded

STUBS = {
    'android/content/pm/PackageManager.java': '''package android.content.pm;
public class PackageManager {
    public static class NameNotFoundException extends Exception { private static final long serialVersionUID = 1L; }
    public long lastUpdateTime = 1700000000000L;
    public PackageManager getPackageInfo(String pkg, int flags) throws NameNotFoundException { return this; }
}''',
    'android/content/res/AssetFileDescriptor.java': '''package android.content.res;
import java.io.*;
public class AssetFileDescriptor implements Closeable {
    public long getStartOffset() { return 0; }
    public long getLength() { return 0; }
    public FileInputStream createInputStream() throws IOException { throw new IOException(); }
    public void close() {}
}''',
    'android/content/Context.java': '''package android.content;
import java.io.*;
public class Context {   // the app's files in <root>/files, the APK's assets in <root>/assets
    public static File root;
    public android.content.pm.PackageManager getPackageManager() { return new android.content.pm.PackageManager(); }
    public String getPackageName() { return "test"; }
    public File getFilesDir() { return new File(root, "files"); }
    public File getCacheDir() { return new File(root, "cache"); }
    public Context getAssets() { return this; }
    public Context getApplicationContext() { return this; }
    public String[] list(String dir) { return new File(root, "assets/" + dir).list(); }
    public InputStream open(String path) throws IOException { return new FileInputStream(new File(root, "assets/" + path)); }
    public android.content.res.AssetFileDescriptor openFd(String path) throws IOException { throw new FileNotFoundException(path); }
}''',
    'dev/peanuts/build/ModdedBuild.java': 'package dev.peanuts.build; class ModdedBuild { static boolean isVariantPack(java.io.File f) { return false; } }',
    'dev/peanuts/app/BuildConfig.java': '''package dev.peanuts.app;
public class BuildConfig { public static boolean NX_GENERIC_HOST = true, NX_MOD_KITS = true; public static String NX_KITS = "bundled", VERSION_NAME = "0.2.3", NX_KITS_KEY = "", NX_PROFILES = "", NX_DMSH_VK_CHAIN = ""; }''',
    'org/json/JSONException.java': ORG_JSON_EXCEPTION, 'org/json/JsonParser.java': ORG_JSON_SHIM,
    'org/json/JSONObject.java': ORG_JSON_OBJECT_JAVA, 'org/json/JSONArray.java': ORG_JSON_ARRAY_JAVA,
}

# Steps <root> <title> <dump> <pack> <the rewrite's recorded state>: what PackService does, one "word<TAB>value" a line
STEPS = r'''package dev.peanuts.app;
import java.io.File;
import java.util.*;
public class Steps extends android.content.Context {
    static final class PackEngine { static final Map<String, String> ENV = new LinkedHashMap<>(); static void setenv(String k, String v) { ENV.put(k, v); } }
    static final class Job {
        static final String[] STEPS = {"identify", "rewrite", "split", "shaders", "pack"};
        static final int REWRITE = 1;
        final Map<String, String> state = new HashMap<>();
        String title; File pack;
        String titleId() { return title; }
        int program() { return 0; }
        String modArgs() { return ""; }
        File pack() { return pack; }
        String stepState(String s) { return state.getOrDefault(s, "pending"); }
        void stepState(String s, String v) { state.put(s, v); }
    }
    void stepLog(Job j, String line) { System.out.println("log\t" + line); }
    void save(Job j, boolean now) { }
    void goOn(Job j) throws Exception {
        @GO_ON@
    }
    String[] rewrite(Job j, File dump, File pack, String v) throws Exception {
        String tool; String[] argv;
        switch ("rewrite") {
            @REWRITE@
            default: return null;
        }
        return argv;
    }
    void environment(Job j, File pack) throws Exception {
        @ENVIRONMENT@
    }
    public static void main(String[] a) throws Exception {
        root = new File(a[0]);
        Steps s = new Steps(); Job j = new Job();
        j.title = a[1]; j.pack = new File(a[3]); j.stepState("rewrite", a[4]);
        s.goOn(j);
        System.out.println("rewrite\t" + j.stepState("rewrite"));
        for (String x : s.rewrite(j, new File(a[2]), j.pack, "0")) System.out.println("argv\t" + x);
        s.environment(j, j.pack);
        PackEngine.ENV.forEach((k, v) -> System.out.println("env\t" + k + "=" + v));
    }
}
'''

# the generic host's tool mode (engine/host/hle_oodle.c DM_OODLE_SERVE) behind host_preload's own profile block
HOST = r'''
#include "profile_rt.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define LOG(fmt, ...) ((void)fprintf(stderr, "[dm] " fmt "\n", ##__VA_ARGS__))
#define die(...) do { LOG("FATAL " __VA_ARGS__); _exit(134); } while (0)
static void preload(void) {
    @PRELOAD@
}
int nxhost_main(int argc, char **argv) {
    (void)argc; (void)argv;
    preload();
    for (uint64_t h[2]; fread(h, sizeof h, 1, stdin) == 1; ) {
        char *in = malloc(h[0]), *out = calloc(1, h[1]);
        if (!in || !out || fread(in, 1, h[0], stdin) != h[0]) return 1;
        strncpy(out, g_profile.name, h[1]);
        fwrite(&h[1], 8, 1, stdout); fwrite(out, 1, h[1], stdout); fflush(stdout);
        free(in); free(out);
    }
    return 0;
}
'''

# scripts/pack_android.py as the app runs it, with a stand-in for the rewriter: the code as it is, and its key
REWRITE = '''import sys
root = sys.argv.pop(1); sys.path[:0] = [root + '/packer', root + '/scripts']
import nso, pack_android
def rewrite(py, srcs, out, jobs, g, in_process=False, xmod=None):
    for m, src in srcs.items():
        (out / f'{m}.patched.bin').write_bytes(bytes(nso.read(str(pack_android.rewriter_src(src, out, m))).image)); (out / f'{m}.android.key').write_text(pack_android.rewrite_key(src, g) + '\\n')
pack_android.rewrite = rewrite
pack_android.main()
'''

# one compressed file of the split
SPLIT = '''import sys
sys.path.insert(0, sys.argv[1] + '/packer')
import shader_split
sys.stdout.write(shader_split.oodle(bytes.fromhex(sys.argv[2]), 64).rstrip(b'\\0').decode())
'''


def cut(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


def module(tag):
    """An NSO of three uncompressed segments (packer/tests/test_nup.py)"""
    hdr, body, at = bytearray(0x100), b'', 0
    hdr[:4] = b'NSO0'; hdr[0x40:0x60] = hashlib.sha256(tag).digest()
    for i, s in enumerate((bytes(range(256)) * 20 + tag, b'read-only ' * 300, b'\x01\x02' * 0x900)):
        struct.pack_into('<III', hdr, 0x10 + i * 0x10, 0x100 + len(body), at, len(s)); struct.pack_into('<I', hdr, 0x60 + 4 * i, len(s))
        hdr[0xa0 + 0x20 * i:0xc0 + 0x20 * i] = hashlib.sha256(s).digest()
        body += s; at = (at + len(s) + 0xfff) & ~0xfff
    struct.pack_into('<I', hdr, 0xc, 0x38); struct.pack_into('<I', hdr, 0x3c, 0x5000)
    return bytes(hdr + body)


def npdm(title):
    d = bytearray(0x100); d[:4] = b'META'; struct.pack_into('<II', d, 0x70, 0x80, 0x20)
    d[0x80:0x84] = b'ACI0'; struct.pack_into('<Q', d, 0x90, int(title, 16))
    return bytes(d)


def can_pack():
    try: import capstone, lz4.block   # noqa: F401  (pack_android.py checks them before any work)
    except ImportError: return False
    return True


@unittest.skipUnless(shutil.which('javac') and shutil.which('java') and shutil.which('cc') and can_pack(), 'needs a JDK, a C compiler, capstone and lz4')
class KitProfile(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='kit_profile_'); cls.addClassCleanup(cls.tmp.cleanup)
        cls.d = d = Path(cls.tmp.name)
        cls.env = {k: v for k, v in os.environ.items() if not k.startswith(('DM_', 'PN_', 'GIT_'))} | {'DM_GAMES_DIR': str(d / 'games'), 'PYTHONDONTWRITEBYTECODE': '1'}
        for t, name in NAMES.items():   # the profile's folder: on the phone the kit's is placed in the unpacked tools (PnkStore.placeForPack)
            (d / 'games' / t).mkdir(parents=True)
            (d / 'games' / t / 'game.tsv').write_text(f'title_id\t0x{t}\nprogram_id\t0x{t}\nname\t{name}\nstatus\tbring-up\nromfs_marker\tData/x.bin\n'
                                                      'mem_reserve\t0x100000000\nmem_alias\t0x10000000\nmodules\tmain sdk\nshader_note\ttest\n', encoding='utf-8')
            g = d / 'dumps' / t / 'base'; (g / 'exefs').mkdir(parents=True); (g / 'romfs/Data').mkdir(parents=True); (g / 'romfs/Data/x.bin').write_bytes(b'x')
            for m in ('main', 'sdk'): (g / 'exefs' / m).write_bytes(module(m.encode()))
            (g / 'exefs/main.npdm').write_bytes(npdm(t))
        # the service's own lines, in a class that has what they use
        s, placed = SERVICE.read_text(encoding='utf-8'), 'PnkStore.unplace(PackNative.repo(), j.titleId(), fresh);'   # goes on from where the kit's tables are in place
        parts = {'@GO_ON@': cut(s, placed, '            int i;\n')[len(placed):], '@REWRITE@': cut(s, 'case "rewrite":\n', 'case "split":\n'),
                 '@ENVIRONMENT@': cut(s, 'for (String key : new String[] {"DM_PROFILE_PATH"', 'PackEngine.setenv("DM_UE_MODULES"')}
        steps = STEPS
        for k, v in parts.items(): steps = steps.replace(k, v)
        for f, text in {**STUBS, 'dev/peanuts/app/Steps.java': steps}.items():
            (d / 'src' / f).parent.mkdir(parents=True, exist_ok=True); (d / 'src' / f).write_text(text, encoding='utf-8')
        build = ('GenericProfile', 'ProfilePairs', 'ProfileManifest', 'Kits', 'ModKits', 'KitNotes', 'BuildListener', 'BuildLogBundle', 'BuildLog', 'PnkStore', 'PnkImporter', 'PnkNative')
        mods = ('ModPort', 'PortInstall', 'ModStore', 'Bflan', 'Bflyt', 'Bntx', 'Msbt', 'Sarc')
        cls.run_ok(['javac', '-encoding', 'UTF-8', '-d', str(d / 'cls'), *map(str, sorted((d / 'src').rglob('*.java'))),
                    *(str(JAVA / 'build' / f'{n}.java') for n in build), *(str(JAVA / 'mods' / f'{n}.java') for n in mods)])
        # the host's library, loaded and called by the worker as on the phone (ue_ondevice.HOST_CODE)
        main = (ROOT / 'engine/host/main.c').read_text(encoding='utf-8')
        block = cut(main[main.index('static void host_preload('):], '{ const char *pp = getenv("DM_PROFILE_PATH");', '#endif')
        (d / 'host.c').write_text(HOST.replace('@PRELOAD@', block), encoding='utf-8')
        cls.run_ok([sys.executable, str(GEN), 'schema-stamp', str(d / 'schema_stamp.h')])
        cls.run_ok(['cc', '-O1', '-shared', '-fPIC', '-I', str(GEN.parent), '-I', str(d), '-o', str(d / 'libnxhost.so'), str(d / 'host.c'), str(GEN.parent / 'profile_rt.c')])
        cls.run_ok([sys.executable, str(GEN), 'profile', APK, str(d / 'app.profile.bin')])

    @classmethod
    def run_ok(cls, cmd, **env):
        r = subprocess.run(cmd, capture_output=True, text=True, env={**cls.env, **env})
        if r.returncode: raise AssertionError(f'{cmd[:3]} ended with {r.returncode}:\n{r.stdout[-3000:]}{r.stderr[-3000:]}')
        return r.stdout

    def phone(self, title):
        """A phone with the kit of this game and an APK that has the other game's profile"""
        w = Path(tempfile.mkdtemp(dir=self.d))
        kit = w / 'files/peanuts/pnk' / title; kit.mkdir(parents=True)
        (kit / '.installed.json').write_text(json.dumps({'title_id': title, 'id': 'peanuts/' + title, 'name': NAMES[title], 'version': '1.0.1', 'tier': 'tables', 'archive_sha256': 'ab' * 32}))
        (w / 'assets/profiles').mkdir(parents=True); shutil.copyfile(self.d / 'app.profile.bin', w / f'assets/profiles/{APK}.profile.bin')
        return w

    def service(self, w, title, rewrite='pending'):
        out = self.run_ok(['java', '-cp', str(self.d / 'cls'), 'dev.peanuts.app.Steps', str(w), title, str(self.d / 'dumps' / title), str(w / 'pack'), rewrite])
        rows = [ln.split('\t', 1) for ln in out.splitlines()]
        return next(v for k, v in rows if k == 'rewrite'), [v for k, v in rows if k == 'argv'], dict(v.split('=', 1) for k, v in rows if k == 'env')

    def rewrite(self, argv):
        self.run_ok([sys.executable, '-c', REWRITE, str(ROOT), *argv])

    def split(self, w, title, env, done=''):
        """What the game's own decoder makes of a compressed file, or the last line the split leaves the file out with"""
        env = {**self.env, **env, 'DM_GAME': title, 'DM_UE_HOST': shlex.quote(sys.executable), 'DM_UE_HOST_LIB': str(self.d / 'libnxhost.so'), 'DM_UE_MODULES': str(w / 'pack'), 'PN_REWRITE_BESIDE_DONE': str(done)}
        r = subprocess.run([sys.executable, '-c', SPLIT, str(ROOT), STREAM.hex()], capture_output=True, text=True, env=env, timeout=120)
        return r.stdout if r.returncode == 0 else r.stderr.strip().splitlines()[-1]

    def test_first_build_with_the_rewrite_beside_the_split(self):
        w = self.phone(KIT)
        _, argv, env = self.service(w, KIT)   # the split's environment is made while the rewrite still runs
        self.rewrite(argv)
        done = w / 'rewrite-beside.done'; done.write_text('0\n')
        self.assertEqual(self.split(w, KIT, env, done), 'Kit Game')

    def test_first_build_with_the_rewrite_before_the_split(self):
        w = self.phone(KIT)
        self.rewrite(self.service(w, KIT)[1])
        state, _, env = self.service(w, KIT, 'done')
        self.assertEqual((state, self.split(w, KIT, env)), ('done', 'Kit Game'))   # and the rewrite does not run again

    def retry(self, old_profile=None):
        """Retry of a build whose rewrite another app version finished: the code is there, a profile.bin this host reads is not"""
        w = self.phone(KIT)
        self.rewrite([a for a in self.service(w, KIT)[1] if a != '--own-profile'])
        if old_profile: (w / 'pack/profile.bin').write_bytes(old_profile)
        state, argv, env = self.service(w, KIT, 'done')
        if state != 'done': self.rewrite(argv); state, _, env = self.service(w, KIT, 'done')
        self.assertEqual((state, self.split(w, KIT, env)), ('done', 'Kit Game'))

    def test_retry_of_a_build_another_app_version_began(self):
        self.retry()

    def test_retry_with_a_profile_of_another_form(self):
        self.retry(struct.pack('<II', 0x504E5052, 7) + bytes(64))

    def test_a_game_the_app_knows_keeps_the_apps_profile(self):
        w = self.phone(APK)
        state, argv, env = self.service(w, APK, 'done')
        self.assertEqual((state, '--own-profile' in argv), ('done', False))
        self.rewrite(argv)
        self.assertFalse((w / 'pack/profile.bin').exists())
        self.assertEqual(Path(env['DM_PROFILE_PATH']), w / f'files/peanuts/profiles/{APK}.profile.bin')
        self.assertEqual(self.split(w, APK, env), 'App Game')


if __name__ == '__main__':
    unittest.main()
