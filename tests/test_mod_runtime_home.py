"""ModRuntime.home resolution for picked .nup stand-in paths (PickedNup/PickedPath) vs normal builds."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
JAVA = REPO / 'app/src/main/java/dev/peanuts'
SRCS = [
    JAVA / 'build/Compressed.java',
    JAVA / 'build/NspDirect.java',
    JAVA / 'mods/ModRuntime.java',
    JAVA / 'mods/ModStore.java',
    JAVA / 'mods/ModImporter.java',
    JAVA / 'mods/ModShaders.java',
    JAVA / 'mods/ModPort.java',
    JAVA / 'mods/PortInstall.java',
    JAVA / 'mods/Sarc.java',
    JAVA / 'mods/Msbt.java',
    JAVA / 'mods/Bntx.java',
    JAVA / 'mods/Bflan.java',
    JAVA / 'mods/Bflyt.java',
]

CTX_STUB = """package android.content;
import java.io.File;
public class Context { public File getFilesDir() { return null; } }
"""

PREFS_STUB = """package dev.peanuts;
import android.content.Context;
import java.io.File;
public final class PeanutsPrefs {
    public static File buildGameDir(Context c, String id) { return null; }
}
"""

IMPORTER_STUB = """package dev.peanuts.build;
public final class Importer {
    public static final String CLASS = "dev.peanuts.importer.Native";
    static String lastError() { return ""; }
}
"""

RUNNER = """package dev.peanuts.mods;
import java.io.File;
public final class ModRuntimeHomeTest {
    private static void check(boolean ok, String msg) {
        if (!ok) throw new AssertionError(msg);
    }
    public static void main(String[] args) throws Exception {
        File root = new File(args[0]);
        File buildDir = new File(root, "builds/0100ABF008968000");
        File planned = new File(root, "packs");

        // 1. Existing .nup on storage -> its parent folder
        File nupDir = new File(root, "games/Sword");
        nupDir.mkdirs();
        File nup = new File(nupDir, "Sword.nup");
        nup.createNewFile();
        check(nupDir.equals(ModRuntime.resolveHome(nup, false, buildDir, planned)), "existing .nup uses parent");

        // 2. Existing folder dump -> the folder itself
        File dumpDir = new File(root, "games/SwordDump");
        dumpDir.mkdirs();
        check(dumpDir.equals(ModRuntime.resolveHome(dumpDir, false, buildDir, planned)), "existing dump dir uses itself");

        // 3. Existing direct NSP folder -> its parent folder
        File directParent = new File(root, "builds/direct_game");
        File directDir = new File(directParent, "direct");
        directDir.mkdirs();
        new File(directDir, "nsp-direct.tsv").createNewFile();
        check(directParent.equals(ModRuntime.resolveHome(directDir, false, buildDir, planned)), "direct NSP uses parent");

        // 4. Picked .nup stand-in (file does NOT exist on disk by design) -> picked/<key>/ parent, matching GameActivity
        File pickedKeyDir = new File(root, "app/picked/0123456789abcdef");
        File pickedStandIn = new File(pickedKeyDir, "Sword.nup");
        check(!pickedStandIn.exists(), "stand-in must not exist on disk");
        check(pickedKeyDir.equals(ModRuntime.resolveHome(pickedStandIn, true, buildDir, planned)),
              "picked .nup stand-in must use its parent folder, not buildDir/plannedHome");

        // 5. Unbuilt or missing non-picked game -> buildDir if set, else plannedHome
        File missing = new File(root, "gone/Sword.nup");
        check(buildDir.equals(ModRuntime.resolveHome(missing, false, buildDir, planned)), "missing non-picked falls back to buildDir");
        check(planned.equals(ModRuntime.resolveHome(null, false, null, planned)), "null builtGame and buildDir falls back to plannedHome");

        // 6. Mods an earlier Mods page kept for a picked .nup in the build folder's <title ID> move to its home, once
        File oldMod = new File(buildDir, "mods/Run/romfs/a.bin");
        oldMod.getParentFile().mkdirs();
        oldMod.createNewFile();
        check(ModRuntime.adoptMods(buildDir, pickedKeyDir), "the build folder's mods move to the picked game's home");
        check(new File(pickedKeyDir, "mods/Run/romfs/a.bin").isFile() && !new File(buildDir, "mods").exists(), "moved, not copied");
        new File(buildDir, "mods/Other").mkdirs();
        check(!ModRuntime.adoptMods(buildDir, pickedKeyDir), "never over mods the home has");

        // 7. ... but not from a folder where a game of its own lives (its .nup, or a direct NSP folder): those mods are that game's
        File withNup = new File(root, "builds/0100000000000001");
        new File(withNup, "mods/Mine").mkdirs();
        new File(withNup, "Game.nup").createNewFile();
        check(!ModRuntime.adoptMods(withNup, new File(root, "app/picked/1111111111111111")), "a built .nup keeps its mods");
        File withDirect = new File(root, "builds/0100000000000002");
        new File(withDirect, "mods/Mine").mkdirs();
        new File(withDirect, "direct").mkdirs();
        new File(withDirect, "direct/nsp-direct.tsv").createNewFile();
        check(!ModRuntime.adoptMods(withDirect, new File(root, "app/picked/2222222222222222")), "a direct NSP keeps its mods");

        // 8. Per-game mod isolation when multiple games share one gameHome (issue #3565)
        String MK8 = "0100152000022000", TOTK = "0100F2C0115B6000";
        File shared = new File(root, "shared_games");
        shared.mkdirs();
        new File(shared, "MK8.nup").createNewFile();
        new File(shared, "TotK.nup").createNewFile();
        File mk8Root = ModRuntime.modsRoot(shared, MK8);
        File totkRoot = ModRuntime.modsRoot(shared, TOTK);
        check(mk8Root.equals(new File(shared, "mods/" + MK8)), "MK8 gets its own title-ID mods folder");
        check(totkRoot.equals(new File(shared, "mods/" + TOTK)), "TotK gets its own title-ID mods folder");
        makeMod(mk8Root, "CTGP", true);
        check(ModRuntime.mods(shared, MK8).size() == 1, "MK8 sees its own mod");
        check(ModRuntime.mods(shared, TOTK).isEmpty(), "TotK does not see MK8's mod");
        check(ModRuntime.romfsOverlayEnv(null, shared, MK8, null, null) != null, "MK8 launch gets its overlay");
        check(ModRuntime.romfsOverlayEnv(null, shared, TOTK, null, null) == null, "TotK launch gets no overlay");

        // 9. Ambiguous legacy flat mod in a shared folder (2+ games) is NOT migrated or applied to either game
        makeMod(new File(shared, "mods"), "Ambiguous", true);
        check(ModRuntime.mods(shared, MK8).size() == 1, "shared legacy mod is not applied to MK8");
        check(ModRuntime.mods(shared, TOTK).isEmpty(), "shared legacy mod is not applied to TotK");
        check(new File(shared, "mods/Ambiguous/mod.json").isFile(), "shared legacy mod stays untouched");

        // 10. Legacy flat mods in a dedicated single-game folder migrate once into mods/<TITLE_ID>/
        File singleBuild = new File(root, "builds/" + MK8);
        singleBuild.mkdirs();
        makeMod(new File(singleBuild, "mods"), "BuildMod", true);
        check(ModRuntime.mods(singleBuild, MK8).size() == 1, "build folder legacy mod migrates");
        check(new File(singleBuild, "mods/" + MK8 + "/BuildMod/mod.json").isFile(), "build folder mod moved under title ID");
        check(!new File(singleBuild, "mods/BuildMod").exists(), "old build folder mod path gone");

        File singleNupDir = new File(root, "single_nup");
        singleNupDir.mkdirs();
        new File(singleNupDir, "MK8.nup").createNewFile();
        makeMod(new File(singleNupDir, "mods"), "NupMod", true);
        check(ModRuntime.mods(singleNupDir, MK8).size() == 1, "single-.nup folder legacy mod migrates");
        check(new File(singleNupDir, "mods/" + MK8 + "/NupMod/mod.json").isFile(), "single-.nup mod moved under title ID");

        File singleDirect = new File(root, "single_direct");
        new File(singleDirect, "direct").mkdirs();
        new File(singleDirect, "direct/nsp-direct.tsv").createNewFile();
        makeMod(new File(singleDirect, "mods"), "DirectMod", true);
        check(ModRuntime.mods(singleDirect, MK8).size() == 1, "direct NSP folder legacy mod migrates");
        check(new File(singleDirect, "mods/" + MK8 + "/DirectMod/mod.json").isFile(), "direct NSP mod moved under title ID");

        File singlePicked = new File(root, "app/picked/abcdef0123456789");
        singlePicked.mkdirs();
        makeMod(new File(singlePicked, "mods"), "PickedMod", true);
        check(ModRuntime.mods(singlePicked, MK8).size() == 1, "picked .nup folder legacy mod migrates");
        check(new File(singlePicked, "mods/" + MK8 + "/PickedMod/mod.json").isFile(), "picked .nup mod moved under title ID");

        File singleDump = new File(root, "single_dump");
        new File(singleDump, "base").mkdirs();
        makeMod(new File(singleDump, "mods"), "DumpMod", true);
        check(ModRuntime.mods(singleDump, MK8).size() == 1, "folder dump legacy mod migrates");
        check(new File(singleDump, "mods/" + MK8 + "/DumpMod/mod.json").isFile(), "folder dump mod moved under title ID");

        File sharedPacks = new File(root, "shared_packs");
        sharedPacks.mkdirs();
        makeMod(new File(sharedPacks, "mods"), "PacksMod", true);
        check(ModRuntime.mods(sharedPacks, MK8).isEmpty(), "empty/packs folder does not migrate legacy mods");
        check(new File(sharedPacks, "mods/PacksMod/mod.json").isFile(), "packs legacy mod stays untouched");
        System.out.println("ok");
    }

    private static void makeMod(File root, String name, boolean enabled) throws Exception {
        File dir = new File(root, name);
        new File(dir, "romfs").mkdirs();
        new File(dir, "romfs/file.bin").createNewFile();
        ModStore.Mod m = new ModStore.Mod(dir);
        m.name = name; m.version = "1"; m.enabled = enabled; m.order = 0; m.kind = ModStore.KIND_FILES;
        ModStore.save(m);
    }
}
"""


@unittest.skipUnless(shutil.which('javac') and shutil.which('java'), 'no JDK')
class ModRuntimeHomeJvmTest(unittest.TestCase):
    def test_resolve_home_matches_game_activity_for_picked_nup(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            stubs = tmp / 'stubs'
            (stubs / 'android/content').mkdir(parents=True)
            (stubs / 'dev/peanuts/mods').mkdir(parents=True)
            (stubs / 'dev/peanuts/build').mkdir(parents=True)
            ctx = stubs / 'android/content/Context.java'
            prefs = stubs / 'dev/peanuts/PeanutsPrefs.java'
            imp = stubs / 'dev/peanuts/build/Importer.java'
            runner = stubs / 'dev/peanuts/mods/ModRuntimeHomeTest.java'
            ctx.write_text(CTX_STUB, encoding='utf-8')
            prefs.write_text(PREFS_STUB, encoding='utf-8')
            imp.write_text(IMPORTER_STUB, encoding='utf-8')
            runner.write_text(RUNNER, encoding='utf-8')
            classes = tmp / 'classes'
            classes.mkdir()
            cmd = ['javac', '-encoding', 'UTF-8', '-d', str(classes), str(ctx), str(prefs), str(imp), str(runner)] + [str(s) for s in SRCS]
            c = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(c.returncode, 0, c.stderr)
            work = tmp / 'work'
            work.mkdir()
            r = subprocess.run(['java', '-cp', str(classes), 'dev.peanuts.mods.ModRuntimeHomeTest', str(work)],
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), 'ok')


class ModRuntimeHomeWiringTest(unittest.TestCase):
    def test_picked_nup_reflection_matches_picked_nup_signature(self):
        picked = (REPO / 'app/src/main/java/dev/peanuts/app/PickedNup.java').read_text(encoding='utf-8')
        runtime = (JAVA / 'mods/ModRuntime.java').read_text(encoding='utf-8')
        self.assertIn('static boolean is(Context c, File f)', picked)
        self.assertIn('dev.peanuts.app.PickedNup', runtime)
        self.assertIn('getDeclaredMethod("is", Context.class, File.class)', runtime)

    def test_all_ui_callers_use_title_scoped_mods_root(self):
        for rel in ('settings/ModsSection.java', 'mods/ModsTab.java', 'mods/CheatsPage.java'):
            src = (JAVA / rel).read_text(encoding='utf-8')
            self.assertIn('ModRuntime.modsRoot(', src, f'{rel} should use ModRuntime.modsRoot')
            self.assertNotIn('ModRuntime.modsRoot(home)', src, f'{rel} must pass titleId to ModRuntime.modsRoot')
            self.assertNotIn('ModRuntime.modsRoot(s.home)', src, f'{rel} must pass titleId to ModRuntime.modsRoot')


if __name__ == '__main__':
    unittest.main()
